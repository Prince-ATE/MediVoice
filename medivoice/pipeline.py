"""
Processing pipeline / orchestrator  (replaces EventBridge + AI-Processor Lambda)
================================================================================
Runs the four AI stages for one consultation in a background thread and
records the state transitions of the AUDIO_FILES status field::

    PENDING -> TRANSCRIBED -> TRANSLATED -> ANALYZED -> COMPLETED
         \\__________\\___________\\___________\\--> ERROR

Progress for the dashboard is kept in ``JOBS`` (in-memory) and every stage
result is persisted in D4-D7 as soon as it is produced, so a crash never
loses finished work.

Public functions
----------------
``start_job(app, audio_id, typed_text=None)`` - queue a consultation
``job_status(audio_id)``                     - progress dict for the UI
"""
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from . import db
from .services.medical_nlp import get_medical_nlp
from .services.report_generator import TemplateReportGenerator, get_report_generator
from .services.speech import PassThroughTranslator, get_transcriber, get_translator

STAGES = ("transcribe", "translate", "analyse", "report")
JOBS = {}                      # audio_id -> progress dict
_jobs_lock = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="medivoice-pipeline")


def _update(audio_id, **changes):
    with _jobs_lock:
        JOBS.setdefault(audio_id, {"stages": {s: "waiting" for s in STAGES}, "timings": {}})
        JOBS[audio_id].update({k: v for k, v in changes.items() if k != "stage_state"})
        if "stage_state" in changes:
            stage, state = changes["stage_state"]
            JOBS[audio_id]["stages"][stage] = state


def job_status(audio_id):
    with _jobs_lock:
        job = JOBS.get(audio_id)
        return None if job is None else {**job, "stages": dict(job["stages"]),
                                         "timings": dict(job["timings"])}


def start_job(app, audio_id, typed_text=None):
    """Queue the pipeline for ``audio_id``.  ``typed_text`` skips speech stages."""
    _update(audio_id, state="queued", message="Waiting for a free worker...",
            started=time.time(), error=None)
    return _executor.submit(run_pipeline, app, audio_id, typed_text)


def run_pipeline(app, audio_id, typed_text=None):
    """Execute P3 -> P6 for one consultation.  Safe to call synchronously in tests."""
    cfg = app.config
    conn = db.connect(cfg["DATABASE_PATH"])
    started = time.time()
    stage = "transcribe"
    try:
        audio = db.get_audio(conn, audio_id)
        patient = dict(db.get_patient(conn, audio["patient_id"]))
        source_lang = "en" if typed_text is not None else cfg["SOURCE_LANGUAGE"]
        storage = app.extensions["medivoice_storage"]

        def timed(name, fn):
            _update(audio_id, state="running", message=f"{name.title()} in progress...",
                    stage_state=(name, "running"))
            t0 = time.time()
            result = fn()
            with _jobs_lock:
                JOBS[audio_id]["timings"][name] = round(time.time() - t0, 2)
            _update(audio_id, stage_state=(name, "done"))
            return result

        with storage.as_temp_file(audio["stored_path"], audio["file_format"]) as tmp_audio:
            # ---- P3 Transcription ------------------------------------------
            stage = "transcribe"
            if typed_text is not None:
                transcriber_name, hindi = "typed-text", typed_text
                _update(audio_id, stage_state=("transcribe", "skipped"))
            else:
                transcriber = get_transcriber(cfg)
                transcriber_name = transcriber.name
                hindi, duration = timed("transcribe",
                                        lambda: transcriber.transcribe(tmp_audio, source_lang))
                if not hindi:
                    raise ValueError("No speech could be recognised in the audio")
            transcript_id = db.save_transcript(conn, audio_id, hindi, source_lang, transcriber_name)
            db.set_audio_status(conn, audio_id, "TRANSCRIBED")

            # ---- P4 Translation --------------------------------------------
            stage = "translate"
            translator = PassThroughTranslator() if source_lang == "en" else get_translator(cfg)
            if source_lang == "en":
                english = hindi
                _update(audio_id, stage_state=("translate", "skipped"))
            else:
                english = timed("translate",
                                lambda: translator.translate(hindi, source_lang, tmp_audio))
            translation_id = db.save_translation(conn, transcript_id, english, source_lang,
                                                 translator.name)
            db.set_audio_status(conn, audio_id, "TRANSLATED")

        # ---- P5 Medical analysis -------------------------------------------
        stage = "analyse"
        nlp = get_medical_nlp(cfg)
        analysis = timed("analyse", lambda: nlp.analyse(english))
        analysis_id = db.save_analysis(conn, translation_id, analysis["engine"],
                                       analysis["masked_text"], analysis["entities"])
        demo = analysis["demographics"]
        db.update_patient_demographics(conn, patient["patient_id"], demo["name"], demo["age"],
                                       demo["gender"])
        patient = dict(db.get_patient(conn, patient["patient_id"]))
        patient_info = {"patient_id": patient["patient_id"], "name": patient["full_name"],
                        "age": patient["age"], "gender": patient["gender"]}
        db.set_audio_status(conn, audio_id, "ANALYZED")

        # ---- P6 Report generation (with template fallback) -----------------
        stage = "report"

        def make_report():
            generator = get_report_generator(cfg)
            try:
                return generator.generate(english, analysis, patient_info), generator.name
            except Exception as exc:  # noqa: BLE001 - any AI failure -> template fallback
                if isinstance(generator, TemplateReportGenerator):
                    raise
                app.logger.warning("AI report generation failed (%s); using template", exc)
                fallback = TemplateReportGenerator()
                return (fallback.generate(english, analysis, patient_info),
                        f"{fallback.name} (fallback)")

        report, generator_name = timed("report", make_report)
        elapsed = round(time.time() - started, 2)
        db.save_report(conn, analysis_id, report, generator_name, elapsed)
        db.set_audio_status(conn, audio_id, "COMPLETED")
        db.write_audit(conn, audio["user_id"], "REPORT_GENERATED", "audio_file", audio_id,
                       details=f"{generator_name}; {elapsed}s")
        _update(audio_id, state="completed", message=f"Report ready in {elapsed} s", elapsed=elapsed)
    except Exception as exc:  # noqa: BLE001 - record any failure against the job
        app.logger.error("Pipeline failed for audio %s: %s\n%s", audio_id, exc, traceback.format_exc())
        message = f"{stage.title()} failed: {exc}"
        try:
            db.set_audio_status(conn, audio_id, "ERROR", message[:500])
        except Exception:  # noqa: BLE001
            pass
        _update(audio_id, state="error", message=message, error=message,
                stage_state=(stage, "error"))
    finally:
        conn.close()


def reanalyse(app, audio_id):
    """Re-run P5 and P6 from the stored English translation.

    Used after the medical knowledge base (lexicon) has been extended: the
    expensive speech stages are not repeated.  Old analysis/report rows are
    replaced in one transaction (ON DELETE CASCADE removes entities/report).
    """
    cfg = app.config
    conn = db.connect(cfg["DATABASE_PATH"])
    try:
        row = conn.execute(
            """SELECT a.audio_id, a.user_id, a.patient_id, tr.translation_id, tr.translated_text,
                      r.processing_seconds
                 FROM audio_files a JOIN transcripts t ON t.audio_id = a.audio_id
                 JOIN translations tr ON tr.transcript_id = t.transcript_id
                 LEFT JOIN analyses an ON an.translation_id = tr.translation_id
                 LEFT JOIN reports r ON r.analysis_id = an.analysis_id
                WHERE a.audio_id = ?""", (audio_id,)).fetchone()
        if row is None:
            raise ValueError(f"Consultation {audio_id} has no translation to analyse")
        analysis = get_medical_nlp(cfg).analyse(row["translated_text"])
        patient = dict(db.get_patient(conn, row["patient_id"]))
        patient_info = {"patient_id": patient["patient_id"], "name": patient["full_name"],
                        "age": patient["age"], "gender": patient["gender"]}
        report = TemplateReportGenerator().generate(row["translated_text"], analysis, patient_info) \
            if cfg["REPORT_PROVIDER"] == "template" else \
            get_report_generator(cfg).generate(row["translated_text"], analysis, patient_info)
        conn.execute("DELETE FROM analyses WHERE translation_id = ?", (row["translation_id"],))
        conn.commit()
        analysis_id = db.save_analysis(conn, row["translation_id"], analysis["engine"],
                                       analysis["masked_text"], analysis["entities"])
        db.save_report(conn, analysis_id, report, "template-engine (re-analysed)"
                       if cfg["REPORT_PROVIDER"] == "template" else cfg["REPORT_PROVIDER"],
                       row["processing_seconds"])
        db.set_audio_status(conn, audio_id, "COMPLETED")
        db.write_audit(conn, None, "REPORT_REANALYSED", "audio_file", audio_id)
    finally:
        conn.close()
