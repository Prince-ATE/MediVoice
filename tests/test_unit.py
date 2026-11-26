"""
Unit tests (UT-xx) - each function/class is tested in isolation.
The IDs match the unit test case table in the project report.
"""
import sqlite3

import pytest

from medivoice import db
from medivoice.auth import hash_password, validate_password
from medivoice.services.medical_nlp import LocalMedicalNLP, detect_phi, parse_dosage
from medivoice.services.report_generator import (TemplateReportGenerator, parse_json_reply,
                                                 validate_report)
from medivoice.storage import SecureStorage

NLP = LocalMedicalNLP()


# ---------------------------------------------------------------- Module 5
def test_ut01_symptom_with_icd10_and_duration():
    r = NLP.analyse("I have fever for 3 days.")
    fever = next(e for e in r["entities"] if e["text"] == "fever")
    assert fever["code"] == "R50.9" and fever["attribute"] == "for 3 days"


def test_ut02_negated_symptom_is_flagged():
    r = NLP.analyse("There is no chest pain but I have a headache.")
    by_text = {e["text"]: e for e in r["entities"]}
    assert by_text["chest pain"]["negated"] is True
    assert by_text["headache"]["negated"] is False  # 'but' ends the negation scope


def test_ut03_longest_match_wins():
    r = NLP.analyse("My blood sugar test and lower back pain.")
    cats = {(e["category"], e["text"]) for e in r["entities"]}
    assert ("TEST", "blood sugar") in cats
    assert ("SYMPTOM", "lower back pain") in cats
    assert not any(e["text"] == "sugar" for e in r["entities"])


def test_ut04_brand_name_maps_to_rxnorm():
    r = NLP.analyse("Take Dolo 650 mg three times a day after food for 5 days.")
    med = next(e for e in r["entities"] if e["category"] == "MEDICATION")
    assert med["code"] == "161"
    assert med["dosage"] == {"strength": "650 mg", "schedule": "1-1-1", "duration_days": "5",
                             "meal_timing": "After Food", "route": None}


@pytest.mark.parametrize("sentence,schedule", [
    ("metformin twice a day", "1-0-1"), ("cetirizine at night", "0-0-1"),
    ("paracetamol if needed", "SOS"), ("amlodipine once daily", "1-0-0")])
def test_ut05_frequency_parsing(sentence, schedule):
    assert parse_dosage(sentence)["schedule"] == schedule


def test_ut06_duration_in_weeks_converted_to_days():
    assert parse_dosage("take it for 2 weeks")["duration_days"] == "14"


def test_ut07_phi_detection_and_masking():
    phi, masked, demo = detect_phi("My name is Ramesh Kumar, I am 45 years old. Call 9876543210.")
    assert demo["name"] == "Ramesh Kumar" and demo["age"] == 45
    assert "[NAME]" in masked and "[AGE]" in masked and "[PHONE]" in masked
    assert "9876543210" not in masked and {p["description"] for p in phi} == {"NAME", "AGE", "PHONE"}


def test_ut08_gender_inference():
    _, _, demo = detect_phi("She has had fever. Her mother is diabetic.")
    assert demo["gender"] == "Female"


# ---------------------------------------------------------------- Module 6
def _report(text):
    analysis = NLP.analyse(text)
    return TemplateReportGenerator().generate(
        text, analysis, {"patient_id": "PT-ABC12", "name": None, "age": None, "gender": None})


def test_ut09_template_report_has_all_sections():
    rep = _report("I have fever for 3 days and dry cough. Take paracetamol 500 mg twice a day.")
    validate_report(rep)
    assert rep["diagnosis"][0]["icd10_code"] == "R50.9"
    assert rep["medications"][0]["rxnorm_code"] == "161"
    assert any("fluids" in s for s in rep["supportive_care"])


def test_ut10_condition_becomes_primary_diagnosis():
    rep = _report("Patient has a history of diabetes and hypertension.")
    assert rep["diagnosis"][0] == {"type": "Primary", "condition":
                                   "Type 2 diabetes mellitus without complications", "icd10_code": "E11.9"}
    assert rep["diagnosis"][1]["icd10_code"] == "I10"


def test_ut11_vitals_and_allergy_extraction():
    rep = _report("BP is 140/90 and temperature 101 F. She is allergic to penicillin.")
    assert "BP 140/90 mmHg" in rep["clinical_findings"]["vital_signs"]
    assert rep["allergies"] == ["Penicillin"]


def test_ut12_validate_report_rejects_incomplete():
    with pytest.raises(ValueError):
        validate_report({"patient_information": {}})


def test_ut13_parse_json_reply_strips_fences():
    assert parse_json_reply('```json\n{"a": 1}\n```') == {"a": 1}


# ---------------------------------------------------------------- Module 1
@pytest.mark.parametrize("pwd,ok", [("Short1A", False), ("alllowercase1", False),
                                    ("NoDigitsHere", False), ("GoodPass1", True)])
def test_ut14_password_policy(pwd, ok):
    assert (validate_password(pwd) is None) == ok


def test_ut15_password_hash_is_salted():
    h1, h2 = hash_password("GoodPass1"), hash_password("GoodPass1")
    assert h1 != h2 and h1.startswith("scrypt:")


# ---------------------------------------------------------------- storage
def test_ut16_encrypted_storage_roundtrip(tmp_path):
    s = SecureStorage(tmp_path / "s", tmp_path / "k.key", encrypt=True)
    rel = s.save("PT-ABC12", b"secret audio", "mp3")
    assert rel.endswith(".mp3.enc")
    assert b"secret audio" not in (tmp_path / "s" / rel).read_bytes()  # ciphertext on disk
    assert s.read(rel) == b"secret audio"


def test_ut17_storage_rejects_path_traversal(tmp_path):
    s = SecureStorage(tmp_path / "s", tmp_path / "k.key")
    with pytest.raises(ValueError):
        s.read("../../etc/passwd")


# ---------------------------------------------------------------- database
def test_ut18_constraints_enforced(app):
    conn = db.connect(app.config["DATABASE_PATH"])
    with pytest.raises(sqlite3.IntegrityError):  # CHECK on role
        conn.execute("INSERT INTO users (full_name, email, password_hash, role) "
                     "VALUES ('X Y', 'x@y.com', 'h', 'superuser')")
    with pytest.raises(sqlite3.IntegrityError):  # CHECK on patient id format
        conn.execute("INSERT INTO patients (patient_id, created_by) VALUES ('BAD', 1)")
    with pytest.raises(sqlite3.IntegrityError):  # FOREIGN KEY
        conn.execute("INSERT INTO patients (patient_id, created_by) VALUES ('PT-AAA11', 999)")
    conn.close()


def test_ut19_audit_log_is_append_only(app):
    conn = db.connect(app.config["DATABASE_PATH"])
    db.write_audit(conn, None, "TEST")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("DELETE FROM audit_logs")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("UPDATE audit_logs SET action = 'X'")
    conn.close()


def test_ut20_patient_id_format(app):
    conn = db.connect(app.config["DATABASE_PATH"])
    pid = db.create_patient(conn, 1)
    assert len(pid) == 8 and pid.startswith("PT-") and pid[3:6].isalpha() and pid[6:].isdigit()
    conn.close()


# ------------------------------------------- regressions found in system testing
def test_ut21_dosage_is_parsed_per_medicine():
    r = NLP.analyse("Take Dolo 650 mg three times a day after food for 5 days and "
                    "cetirizine 10 mg at night for 5 days.")
    meds = {e["text"].lower(): e["dosage"] for e in r["entities"] if e["category"] == "MEDICATION"}
    assert meds["dolo"]["strength"] == "650 mg" and meds["dolo"]["schedule"] == "1-1-1"
    assert meds["cetirizine"]["strength"] == "10 mg" and meds["cetirizine"]["schedule"] == "0-0-1"


def test_ut22_disease_name_followed_by_test_is_a_test():
    r = NLP.analyse("Get a CBC and dengue NS1 test done.")
    assert not any(e["category"] == "CONDITION" for e in r["entities"])
    assert [e["text"] for e in r["entities"] if e["category"] == "TEST"] == ["CBC", "dengue NS1 test"]


def test_ut23_come_back_is_not_anatomy():
    r = NLP.analyse("Come back after 3 days. I have lower back pain.")
    assert not any(e["category"] == "ANATOMY" for e in r["entities"])
    assert any(e["text"] == "lower back pain" for e in r["entities"])


def test_ut24_hypothetical_finding_is_not_a_complaint():
    text = "If the cough increases, come back. In case of fever give paracetamol. I have a headache."
    r = NLP.analyse(text)
    hyp = {e["text"] for e in r["entities"] if e.get("hypothetical")}
    assert hyp == {"cough", "fever"}
    rep = TemplateReportGenerator().generate(text, r, {"patient_id": "PT-ABC12", "name": None,
                                                       "age": None, "gender": None})
    assert rep["chief_complaints"] == ["Headache"]
    assert any("warning signs" in n for n in rep["additional_notes"])


def test_ut25_shared_duration_only_for_bare_medicine_names():
    r = NLP.analyse("Take ondansetron 4 mg if needed and metronidazole 400 mg three times a day for 5 days. "
                    "Take Dolo and cetirizine twice a day for 3 days.")
    d = {e["text"].lower(): e["dosage"] for e in r["entities"] if e["category"] == "MEDICATION"}
    assert d["ondansetron"]["schedule"] == "SOS" and d["ondansetron"]["duration_days"] is None
    assert d["metronidazole"]["duration_days"] == "5"
    assert d["dolo"]["schedule"] == "1-0-1" and d["dolo"]["duration_days"] == "3"
