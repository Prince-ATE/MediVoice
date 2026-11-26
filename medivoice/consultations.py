"""
Module 2 - Patient Registration & Audio Upload  (DFD process P2)
================================================================
Dashboard, new-consultation form (upload / record in browser / type text),
server-side validation, encrypted storage and the live status API used by
the progress tracker.

Validation checks (server side - client side checks in ``static/js/app.js``
are only a convenience and are never trusted):

* file present and extension in ``ALLOWED_EXTENSIONS``
* size <= ``MAX_UPLOAD_MB`` (also enforced by Flask ``MAX_CONTENT_LENGTH``)
* the file really decodes as audio and lasts <= ``MAX_AUDIO_MINUTES``
* patient age 0-130, gender from a fixed list, name <= 100 characters
* typed consultation text 20-20 000 characters
"""
import os
import tempfile

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template,
                   request, url_for)
from werkzeug.utils import secure_filename

from . import db, pipeline
from .auth import audit, login_required
from .services.speech import probe_duration

bp = Blueprint("consultations", __name__)

GENDERS = ("Male", "Female", "Other")


def can_access(row):
    """Doctors may only see their own consultations; admins see all."""
    return g.user["role"] == "admin" or row["user_id"] == g.user["user_id"]


def get_owned_consultation(audio_id):
    row = db.get_audio(db.get_db(), audio_id)
    if row is None:
        abort(404)
    if not can_access(row):
        audit("ACCESS_DENIED", "audio_file", audio_id)
        abort(403)
    return row


def _parse_patient_form(form):
    """Validate the optional demographic fields. Returns (values, error)."""
    name = (form.get("patient_name") or "").strip()
    age_raw = (form.get("patient_age") or "").strip()
    gender = (form.get("patient_gender") or "").strip()
    if len(name) > 100:
        return None, "Patient name must be at most 100 characters."
    age = None
    if age_raw:
        if not age_raw.isdigit() or not 0 <= int(age_raw) <= 130:
            return None, "Age must be a whole number between 0 and 130."
        age = int(age_raw)
    if gender and gender not in GENDERS:
        return None, "Please choose a valid gender."
    return {"full_name": name or None, "age": age, "gender": gender or None}, None


@bp.route("/")
@login_required
def dashboard():
    conn = db.get_db()
    scope = None if g.user["role"] == "admin" else g.user["user_id"]
    stats = db.dashboard_stats(conn, scope)
    recent = db.search_consultations(conn, user_id=scope, limit=8)
    cfg = current_app.config
    return render_template("dashboard.html", stats=stats, recent=recent, genders=GENDERS,
                           allowed=sorted(cfg["ALLOWED_EXTENSIONS"]), max_mb=cfg["MAX_UPLOAD_MB"],
                           max_minutes=cfg["MAX_AUDIO_MINUTES"])


@bp.route("/consultations/new", methods=["POST"])
@login_required
def create():
    """Create patient + audio record, store the file encrypted and start processing."""
    cfg = current_app.config
    wants_json = request.accept_mimetypes.best == "application/json"

    def fail(message, code=400):
        if wants_json:
            return jsonify({"ok": False, "error": message}), code
        flash(message, "error")
        return redirect(url_for("consultations.dashboard"))

    patient_values, error = _parse_patient_form(request.form)
    if error:
        return fail(error)

    mode = request.form.get("mode", "audio")
    typed_text = None
    if mode == "text":
        typed_text = (request.form.get("consultation_text") or "").strip()
        if not 20 <= len(typed_text) <= 20000:
            return fail("Consultation text must be between 20 and 20 000 characters.")
        data, extension, original = typed_text.encode("utf-8"), "txt", "typed-consultation.txt"
        duration = None
    else:
        upload = request.files.get("audio_file")
        if upload is None or not upload.filename:
            return fail("Please choose or record an audio file.")
        original = secure_filename(upload.filename) or "recording.webm"
        extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if extension not in cfg["ALLOWED_EXTENSIONS"]:
            return fail(f"Unsupported file type '.{extension}'. Allowed: "
                        f"{', '.join(sorted(cfg['ALLOWED_EXTENSIONS']))}.")
        data = upload.read()
        if not data:
            return fail("The uploaded file is empty.")
        if len(data) > cfg["MAX_CONTENT_LENGTH"]:
            return fail(f"File is larger than {cfg['MAX_UPLOAD_MB']} MB.", 413)

        # decode check: make sure it is real audio and within the duration limit
        fd, tmp = tempfile.mkstemp(suffix=f".{extension}")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            duration = probe_duration(tmp)
        finally:
            os.remove(tmp)
        if duration is None and not cfg["TESTING"]:
            return fail("The file could not be read as audio. Please upload a valid recording.")
        if duration and duration > cfg["MAX_AUDIO_MINUTES"] * 60:
            return fail(f"Audio is longer than {cfg['MAX_AUDIO_MINUTES']} minutes.")

    conn = db.get_db()
    patient_id = db.create_patient(conn, g.user["user_id"], **patient_values)
    storage = current_app.extensions["medivoice_storage"]
    stored_path = storage.save(patient_id, data, extension)
    audio_id = db.create_audio(conn, patient_id, g.user["user_id"], original, stored_path,
                               extension, len(data), duration, storage.encrypt)
    audit("CONSULTATION_UPLOADED", "audio_file", audio_id,
          details=f"{patient_id}; {original}; {len(data)} bytes")
    pipeline.start_job(current_app._get_current_object(), audio_id, typed_text)

    target = url_for("consultations.detail", audio_id=audio_id)
    if wants_json:
        return jsonify({"ok": True, "audio_id": audio_id, "patient_id": patient_id, "url": target})
    return redirect(target)


@bp.route("/consultations/<int:audio_id>")
@login_required
def detail(audio_id):
    get_owned_consultation(audio_id)
    consultation = db.get_consultation(db.get_db(), audio_id)
    if consultation["report_id"]:
        audit("REPORT_VIEWED", "report", consultation["report_id"])
    return render_template("consultation.html", c=consultation,
                           job=pipeline.job_status(audio_id), stages=pipeline.STAGES)


@bp.route("/api/consultations/<int:audio_id>/status")
@login_required
def status(audio_id):
    row = get_owned_consultation(audio_id)
    job = pipeline.job_status(audio_id) or {}
    return jsonify({
        "audio_id": audio_id,
        "status": row["status"],
        "error": row["error_message"],
        "state": job.get("state"),
        "message": job.get("message"),
        "stages": job.get("stages", {}),
        "timings": job.get("timings", {}),
    })


@bp.route("/consultations/<int:audio_id>/retry", methods=["POST"])
@login_required
def retry(audio_id):
    """Re-run a failed consultation from the beginning."""
    row = get_owned_consultation(audio_id)
    if row["status"] != "ERROR":
        flash("Only failed consultations can be retried.", "error")
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    conn = db.get_db()
    with conn:  # remove partial results; cascades to D5-D7
        conn.execute("DELETE FROM transcripts WHERE audio_id = ?", (audio_id,))
        conn.execute("UPDATE audio_files SET status = 'PENDING', error_message = NULL, "
                     "completed_at = NULL WHERE audio_id = ?", (audio_id,))
    typed_text = None
    if row["file_format"] == "txt":
        storage = current_app.extensions["medivoice_storage"]
        typed_text = storage.read(row["stored_path"]).decode("utf-8")
    audit("CONSULTATION_RETRIED", "audio_file", audio_id)
    pipeline.start_job(current_app._get_current_object(), audio_id, typed_text)
    return redirect(url_for("consultations.detail", audio_id=audio_id))
