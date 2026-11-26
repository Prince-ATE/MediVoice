"""
Collect the performance figures and sample input/output for the report.

Uploads consultations through the real web interface (Playwright), waits for
processing, reads the per-stage timings from the status API and the stored
texts/entities from the database, and writes docs/report/measurements.json.

    python docs/measure.py --url http://127.0.0.1:5055 --doctor doctor@x:Pass1 \
        --db /path/to/instance/medivoice.db --audio "Sample 1=/path/a.aac" --audio "Sample 2=/path/b.aac"
"""
import argparse
import json
import platform
import sqlite3
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent / "report" / "measurements.json"
TYPED_SAMPLE = (
    "Doctor: Good morning, what is your name and age? Patient: My name is Sunita Sharma and I am 34 years "
    "old. I have had fever for 3 days and a dry cough since yesterday. There is no chest pain but I have a "
    "headache and body ache. I have a history of diabetes and I take metformin 500 mg twice a day after food. "
    "Doctor: Your temperature is 101 F and BP is 130/85. I am not aware of any allergies? Patient: No known "
    "allergies. Doctor: Take Dolo 650 mg three times a day after food for 5 days and cetirizine 10 mg at night "
    "for 5 days. Get a CBC and dengue NS1 test done and come back after 3 days."
)


def login(page, base, creds):
    email, password = creds.split(":", 1)
    page.goto(f"{base}/login")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")


def submit(page, base, audio=None, text=None, name=None):
    page.goto(f"{base}/")
    if name:
        page.fill("input[name=patient_name]", name)
    if text:
        page.click("button[data-mode=text]")
        page.fill("#consultationText", text)
    else:
        page.set_input_files("#audioFile", audio)
    page.click("#submitBtn")
    page.wait_for_url("**/consultations/*", timeout=180000)
    return int(page.url.rstrip("/").split("/")[-1])


def wait(page, base, audio_id, timeout=3600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = page.request.get(f"{base}/api/consultations/{audio_id}/status").json()
        if s["status"] in ("COMPLETED", "ERROR"):
            return s, time.time() - t0
        time.sleep(2)
    raise TimeoutError(audio_id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5055")
    ap.add_argument("--doctor", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--audio", action="append", default=[], help="Label=path")
    ap.add_argument("--model", default="medium")
    args = ap.parse_args()
    base = args.url.rstrip("/")
    db = sqlite3.connect(args.db)
    db.row_factory = sqlite3.Row
    result = {"machine": f"{platform.machine()} {platform.system()} {platform.mac_ver()[0] or ''}".strip(),
              "model": args.model, "performance": [], "audio_samples": []}

    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        login(page, base, args.doctor)

        # typed consultation -----------------------------------------------
        aid = submit(page, base, text=TYPED_SAMPLE)
        status, _ = wait(page, base, aid)
        rep = db.execute("""SELECT r.report_json, r.processing_seconds, an.analysis_id
                              FROM transcripts t JOIN translations tr ON tr.transcript_id = t.transcript_id
                              JOIN analyses an ON an.translation_id = tr.translation_id
                              JOIN reports r ON r.analysis_id = an.analysis_id WHERE t.audio_id = ?""",
                         (aid,)).fetchone()
        ents = [dict(category=e["category"], text=e["entity_text"], code=e["code"],
                     description=e["description"], attribute=e["attribute"], negated=bool(e["is_negated"]))
                for e in db.execute("SELECT * FROM medical_entities WHERE analysis_id = ? ORDER BY entity_id",
                                    (rep["analysis_id"],))]
        result["typed_sample"] = {"audio_id": aid, "input": TYPED_SAMPLE, "entities": ents,
                                  "report": json.loads(rep["report_json"])}
        result["typed_seconds"] = rep["processing_seconds"]

        # recorded consultations -------------------------------------------
        for spec in args.audio:
            label, path = spec.split("=", 1)
            aid = submit(page, base, audio=path)
            status, wall = wait(page, base, aid)
            row = db.execute("""SELECT a.duration_seconds, t.transcript_text, tr.translated_text, r.processing_seconds
                                  FROM audio_files a JOIN transcripts t ON t.audio_id = a.audio_id
                                  JOIN translations tr ON tr.transcript_id = t.transcript_id
                                  JOIN analyses an ON an.translation_id = tr.translation_id
                                  JOIN reports r ON r.analysis_id = an.analysis_id WHERE a.audio_id = ?""",
                             (aid,)).fetchone()
            tm = status["timings"]
            result["performance"].append({
                "label": label, "audio_id": aid, "duration": row["duration_seconds"], "model": args.model,
                "transcribe": tm.get("transcribe", 0), "translate": tm.get("translate", 0),
                "analyse": tm.get("analyse", 0), "report": tm.get("report", 0),
                "total": row["processing_seconds"]})
            result["audio_samples"].append({"label": label, "audio_id": aid, "duration": row["duration_seconds"],
                                            "hindi": row["transcript_text"], "english": row["translated_text"]})
            print(label, result["performance"][-1])

    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print("written", OUT)


if __name__ == "__main__":
    main()
