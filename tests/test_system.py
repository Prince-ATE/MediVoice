"""
Integration and system tests (ST-xx) - exercise complete user flows through
the HTTP interface with the mock speech providers.  IDs match the system
test case table in the project report.
"""
import json

from medivoice import db
from .conftest import ADMIN, DOCTOR, fake_audio, login, wait_for


def _upload(client, **extra):
    data = {"audio_file": fake_audio(), "mode": "audio", **extra}
    return client.post("/consultations/new", data=data, content_type="multipart/form-data",
                       headers={"Accept": "application/json"})


def test_st01_protected_pages_require_login(client):
    for url in ("/", "/reports", "/admin/users", "/api/reports"):
        r = client.get(url)
        assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_st02_login_success_and_logout(client):
    r = login(client, DOCTOR)
    assert r.status_code == 302
    assert b"Welcome" in client.get("/").data
    client.post("/logout")
    assert client.get("/").status_code == 302


def test_st03_wrong_password_rejected_without_user_enumeration(client):
    r1 = client.post("/login", data={"email": DOCTOR[0], "password": "wrong"}, follow_redirects=True)
    r2 = client.post("/login", data={"email": "nobody@x.com", "password": "wrong"}, follow_redirects=True)
    assert b"Invalid e-mail or password" in r1.data and b"Invalid e-mail or password" in r2.data


def test_st04_account_locks_after_five_failures(client, app):
    for _ in range(5):
        client.post("/login", data={"email": DOCTOR[0], "password": "wrong"})
    r = login(client, DOCTOR)  # correct password, but locked
    assert r.status_code == 200 and b"locked" in r.data


def test_st05_end_to_end_audio_to_report(doctor, app):
    r = _upload(doctor, patient_name="Sunita Devi", patient_age="34", patient_gender="Female")
    body = r.get_json()
    assert r.status_code == 200 and body["ok"]
    assert wait_for(app, body["audio_id"]) == "COMPLETED"

    c = db.get_consultation(db.connect(app.config["DATABASE_PATH"]), body["audio_id"])
    assert c["transcript_text"] and c["translated_text"]
    assert c["report"]["patient_information"]["name"] == "Sunita Devi"
    assert any(d["icd10_code"] == "R50.9" for d in c["report"]["diagnosis"])
    assert any(m["rxnorm_code"] == "161" for m in c["report"]["medications"])

    page = doctor.get(f"/consultations/{body['audio_id']}")
    assert b"Medical report" in page.data and b"R50.9" in page.data


def test_st06_typed_text_mode(doctor, app):
    r = doctor.post("/consultations/new", data={
        "mode": "text", "consultation_text": "I have loose motions and vomiting since yesterday. No fever."},
        headers={"Accept": "application/json"})
    audio_id = r.get_json()["audio_id"]
    assert wait_for(app, audio_id) == "COMPLETED"
    c = db.get_consultation(db.connect(app.config["DATABASE_PATH"]), audio_id)
    assert c["transcript_engine"] == "typed-text"
    codes = {d["icd10_code"] for d in c["report"]["diagnosis"]}
    assert {"R19.7", "R11.10"} <= codes and "R50.9" not in codes  # denied fever not diagnosed
    fever = next(e for e in c["entities"] if e["entity_text"].lower() == "fever")
    assert fever["is_negated"] == 1


def test_st07_invalid_upload_rejected(doctor):
    r = doctor.post("/consultations/new", data={"mode": "audio", "audio_file": fake_audio("virus.exe")},
                    content_type="multipart/form-data", headers={"Accept": "application/json"})
    assert r.status_code == 400 and "Unsupported" in r.get_json()["error"]
    r = _upload(doctor, patient_age="200")
    assert r.status_code == 400 and "Age" in r.get_json()["error"]


def test_st08_downloads_pdf_json_html(doctor, app):
    audio_id = _upload(doctor).get_json()["audio_id"]
    wait_for(app, audio_id)
    pdf = doctor.get(f"/reports/{audio_id}/pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")
    js = doctor.get(f"/reports/{audio_id}/json")
    assert json.loads(js.data)["report"]["diagnosis"]
    html = doctor.get(f"/reports/{audio_id}/html")
    assert b"MEDIVOICE HEALTHCARE" in html.data


def test_st09_doctor_cannot_access_other_doctors_report(app, doctor):
    audio_id = _upload(doctor).get_json()["audio_id"]
    wait_for(app, audio_id)
    other = app.test_client()
    login(other, ("other@test.local", "OtherPass1"))
    assert other.get(f"/consultations/{audio_id}").status_code == 403
    assert other.get(f"/reports/{audio_id}/pdf").status_code == 403


def test_st10_admin_only_pages(doctor, admin):
    assert doctor.get("/admin/users").status_code == 403
    assert admin.get("/admin/users").status_code == 200
    assert admin.get("/admin/audit").status_code == 200


def test_st11_admin_creates_user_and_audit_recorded(admin, app):
    r = admin.post("/admin/users", data={"full_name": "Dr New", "email": "new@test.local",
                                         "role": "doctor", "password": "NewPass12"},
                   follow_redirects=True)
    assert b"created" in r.data
    logs = db.list_audit(db.connect(app.config["DATABASE_PATH"]), action="USER_CREATED")
    assert logs and "new@test.local" in logs[0]["details"]


def test_st12_search_and_filter(doctor, app):
    audio_id = _upload(doctor, patient_name="Zubair Khan").get_json()["audio_id"]
    wait_for(app, audio_id)
    assert b"Zubair Khan" in doctor.get("/reports?q=Zubair").data
    assert b"Zubair Khan" not in doctor.get("/reports?status=ERROR").data
    api = doctor.get("/api/reports?q=Zubair").get_json()
    assert api["count"] == 1


def test_st13_delete_cascades(doctor, app):
    audio_id = _upload(doctor).get_json()["audio_id"]
    wait_for(app, audio_id)
    doctor.post(f"/reports/{audio_id}/delete")
    conn = db.connect(app.config["DATABASE_PATH"])
    assert db.get_audio(conn, audio_id) is None
    assert conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM medical_entities").fetchone()[0] == 0


def test_st14_security_headers_present(doctor):
    r = doctor.get("/")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Cache-Control"] == "no-store"


def test_st15_open_redirect_blocked(client):
    r = client.post("/login?next=//evil.com", data={"email": DOCTOR[0], "password": DOCTOR[1]})
    assert r.headers["Location"] == "/"


def test_st16_xss_in_patient_name_is_escaped(doctor, app):
    audio_id = _upload(doctor, patient_name="<script>alert(1)</script>").get_json()["audio_id"]
    wait_for(app, audio_id)
    page = doctor.get(f"/consultations/{audio_id}").data
    assert b"<script>alert(1)</script>" not in page and b"&lt;script&gt;" in page


def test_st17_sql_injection_in_search_is_harmless(doctor):
    r = doctor.get("/reports?q=' OR 1=1; DROP TABLE users; --")
    assert r.status_code == 200
    assert doctor.get("/").status_code == 200  # users table still exists


def test_st18_review_signoff(doctor, app):
    audio_id = _upload(doctor).get_json()["audio_id"]
    wait_for(app, audio_id)
    doctor.post(f"/reports/{audio_id}/review")
    c = db.get_consultation(db.connect(app.config["DATABASE_PATH"]), audio_id)
    assert c["is_reviewed"] == 1


def test_st19_ai_failure_falls_back_to_template(doctor, app, monkeypatch):
    from medivoice import pipeline

    class Broken:
        name = "broken-ai"

        def generate(self, *a):
            raise RuntimeError("model unavailable")

    monkeypatch.setattr(pipeline, "get_report_generator", lambda cfg: Broken())
    audio_id = _upload(doctor).get_json()["audio_id"]
    assert wait_for(app, audio_id) == "COMPLETED"
    c = db.get_consultation(db.connect(app.config["DATABASE_PATH"]), audio_id)
    assert c["generator"] == "template-engine (fallback)"


def test_st20_transcription_failure_sets_error_and_retry_works(doctor, app, monkeypatch):
    from medivoice import pipeline
    from medivoice.services import speech

    class Failing:
        name = "failing"

        def transcribe(self, *a):
            raise RuntimeError("decoder crashed")

    monkeypatch.setattr(pipeline, "get_transcriber", lambda cfg: Failing())
    audio_id = _upload(doctor).get_json()["audio_id"]
    assert wait_for(app, audio_id) == "ERROR"
    status = doctor.get(f"/api/consultations/{audio_id}/status").get_json()
    assert "decoder crashed" in status["error"]

    monkeypatch.setattr(pipeline, "get_transcriber", lambda cfg: speech.MockTranscriber())
    doctor.post(f"/consultations/{audio_id}/retry")
    assert wait_for(app, audio_id) == "COMPLETED"


def test_st21_reanalyse_rebuilds_report_without_speech(doctor, app):
    from medivoice import pipeline
    audio_id = _upload(doctor).get_json()["audio_id"]
    wait_for(app, audio_id)
    pipeline.reanalyse(app, audio_id)
    c = db.get_consultation(db.connect(app.config["DATABASE_PATH"]), audio_id)
    assert c["status"] == "COMPLETED" and c["generator"] == "template-engine (re-analysed)"
    assert any(d["icd10_code"] == "R50.9" for d in c["report"]["diagnosis"])
