"""Chapter 9 Testing."""
import re

from .facts import FACTS as F, measurements, test_results

UNIT = {
    "ut01": ("M5", "Symptom coded with ICD-10 and duration", "\"I have fever for 3 days.\"", "fever -> R50.9, attribute 'for 3 days'"),
    "ut02": ("M5", "Negation detection and scope", "\"There is no chest pain but I have a headache.\"", "chest pain negated; headache not negated"),
    "ut03": ("M5", "Longest match wins", "\"My blood sugar test and lower back pain.\"", "TEST 'blood sugar', SYMPTOM 'lower back pain', no 'sugar'"),
    "ut04": ("M5", "Brand name mapped to RxNorm with dosage", "\"Take Dolo 650 mg three times a day after food for 5 days.\"", "RxCUI 161; 650 mg, 1-1-1, 5 days, After Food"),
    "ut05": ("M5", "Frequency parsing (4 cases)", "twice a day / at night / if needed / once daily", "1-0-1 / 0-0-1 / SOS / 1-0-0"),
    "ut06": ("M5", "Duration in weeks converted", "\"for 2 weeks\"", "duration_days = 14"),
    "ut07": ("M5", "PHI detection and masking", "name, age, phone in a sentence", "[NAME] [AGE] [PHONE] masked; demographics extracted"),
    "ut08": ("M5", "Gender inference", "\"She has had fever. Her mother ...\"", "Female"),
    "ut09": ("M6", "Template report complete and coded", "fever, cough, paracetamol", "all sections; R50.9; RxCUI 161; care advice"),
    "ut10": ("M6", "Condition as primary diagnosis", "\"history of diabetes and hypertension\"", "Primary E11.9, Secondary I10"),
    "ut11": ("M6", "Vitals and allergy extraction", "\"BP is 140/90 ... allergic to penicillin\"", "'BP 140/90 mmHg'; allergy Penicillin"),
    "ut12": ("M6", "Report validation rejects incomplete report", "{patient_information only}", "ValueError"),
    "ut13": ("M6", "AI reply JSON parsing", "```json {...}```", "parsed dictionary"),
    "ut14": ("M1", "Password policy (4 cases)", "Short1A, alllowercase1, NoDigitsHere, GoodPass1", "only GoodPass1 accepted"),
    "ut15": ("M1", "Password hashing is salted scrypt", "same password twice", "different hashes, prefix scrypt:"),
    "ut16": ("Storage", "Encryption round trip", "b'secret audio'", "ciphertext on disk, original after read"),
    "ut17": ("Storage", "Path traversal refused", "'../../etc/passwd'", "ValueError"),
    "ut18": ("DB", "Constraints enforced", "invalid role, bad patient id, unknown FK", "IntegrityError each time"),
    "ut19": ("DB", "Audit log append-only", "UPDATE / DELETE on audit_logs", "aborted by trigger"),
    "ut20": ("DB", "Patient ID format", "create_patient()", "PT + 3 letters + 2 digits"),
    "ut21": ("M5", "Dosage parsed per medicine (regression)", "Dolo 650 mg thrice ... and cetirizine 10 mg at night", "Dolo 650 mg 1-1-1; cetirizine 10 mg 0-0-1"),
    "ut22": ("M5", "Disease name + 'test' is a test (regression)", "\"dengue NS1 test\"", "TEST 'dengue NS1 test', no dengue diagnosis"),
    "ut23": ("M5", "'come back' is not anatomy (regression)", "\"Come back after 3 days ... lower back pain\"", "no ANATOMY 'back'; symptom found"),
    "ut25": ("M5", "Shared duration only for bare names (regression)", "ondansetron if needed ... metronidazole ... for 5 days; Dolo and cetirizine twice a day for 3 days", "ondansetron SOS without days; Dolo 1-0-1, 3 days"),
    "ut24": ("M5/M6", "Hypothetical finding is not a complaint (regression)", "\"If the cough increases ... In case of fever ... I have a headache\"", "cough, fever hypothetical; complaints = [Headache]; listed as warning signs"),
}
SYSTEM = {
    "st01": ("Security", "Protected pages require login", "GET /, /reports, /admin/users, /api/reports without session", "302 to /login"),
    "st02": ("M1", "Login and logout", "valid doctor credentials; then logout", "dashboard shown; afterwards redirected"),
    "st03": ("Security", "No user enumeration", "wrong password; unknown e-mail", "identical generic message"),
    "st04": ("Security", "Account lock-out", "5 wrong passwords, then correct one", "login refused: 'locked'"),
    "st05": ("Integration", "End-to-end audio to report", "audio upload + patient details", "COMPLETED; transcript, translation, R50.9, RxCUI 161; page shows report"),
    "st06": ("Integration", "Typed-text consultation with negation", "\"loose motions and vomiting since yesterday. No fever.\"", "COMPLETED; R19.7, R11.10; fever stored negated, not diagnosed"),
    "st07": ("Validation", "Invalid upload rejected", "virus.exe; age 200", "400 with specific message"),
    "st08": ("M7", "Downloads", "PDF, JSON, HTML", "valid %PDF; JSON with diagnosis; HTML report"),
    "st09": ("Security", "Data isolation between doctors", "doctor B opens doctor A's report and PDF", "403 Forbidden"),
    "st10": ("Security", "Admin-only pages", "doctor and admin open /admin/users", "403 / 200"),
    "st11": ("M8", "Create user is audited", "admin creates user", "user created; USER_CREATED audit row"),
    "st12": ("M7", "Search and filter", "q=name; status=ERROR; API", "found; not found; count 1"),
    "st13": ("M7", "Delete cascades", "delete completed consultation", "no audio, report or entity rows left"),
    "st14": ("Security", "Security headers", "GET /", "CSP default-src 'self', X-Frame-Options DENY, no-store"),
    "st15": ("Security", "Open redirect blocked", "login?next=//evil.com", "redirect to /"),
    "st16": ("Security", "Stored XSS escaped", "patient name <script>alert(1)</script>", "rendered as &lt;script&gt;"),
    "st17": ("Security", "SQL injection harmless", "q=' OR 1=1; DROP TABLE users; --", "200; users table intact"),
    "st18": ("M7", "Review sign-off", "POST review", "is_reviewed = 1"),
    "st19": ("Reliability", "AI failure falls back to template", "report generator raises error", "COMPLETED with 'template-engine (fallback)'"),
    "st20": ("Reliability", "Stage failure and retry", "transcriber raises error; then retry", "ERROR with message; COMPLETED after retry"),
    "st21": ("Maintenance", "Re-analyse from stored translation", "reanalyse(audio_id)", "new report, speech stages not repeated"),
}


def _results():
    out = {}
    for name, _cls, outcome, secs in test_results():
        m = re.match(r"test_(ut\d+|st\d+)", name)
        if m:
            key = m.group(1)
            prev = out.get(key)
            # parametrised tests appear several times - all must pass
            out[key] = ("Fail" if (prev and prev[0] == "Fail") or outcome == "Fail" else "Pass",
                        (prev[1] if prev else 0) + secs)
    return out


def chapter_testing(r):
    r.chapter_heading("Testing")
    res = _results()
    passed = sum(1 for v in res.values() if v[0] == "Pass")

    r.h2("9.1 Testing Techniques")
    r.bullets([
        ("Black-box testing", "test cases derived from the SRS: equivalence classes (valid/invalid file "
         "types, age inside/outside 0-130), boundary values (20-character minimum text, 5th failed "
         "login, 50 MB / 60 min limits) and error guessing (path traversal, script in names, SQL in "
         "search)."),
        ("White-box testing", "test cases that exercise specific branches: negation scope ending at "
         "'but', longest-match tie-breaking, fallback branch of the pipeline, retry branch, "
         "constraint violations in the database."),
        ("Mocking", "mock speech providers (MockTranscriber, MockTranslator) and monkey-patched failing "
         "providers isolate the logic under test from the large speech model."),
    ])
    r.h2("9.2 Testing Strategy")
    r.table(["Level", "Scope", "How performed"], [
        ["Unit testing", "functions/classes of M1, M5, M6, storage, database", "pytest, tests/test_unit.py (UT-01..UT-20)"],
        ["Integration testing", "module interaction: upload > storage > pipeline > database > views",
         "pytest with Flask test client, mock speech (ST-05, ST-06, ST-19, ST-20)"],
        ["System testing", "complete user flows through HTTP incl. downloads, search, admin", "tests/test_system.py (ST-01..ST-20)"],
        ["Security testing", "authentication, authorisation, XSS, SQLi, CSRF, redirects, headers", "ST-01, 03, 04, 09, 10, 14-17 + manual checks"],
        ["Performance testing", "processing time per stage, model sizes", "real recordings, timings recorded by the pipeline"],
        ["User acceptance testing", "usability and report quality with doctors", "guided sessions, checklist (Section 9.7)"],
        ["Regression testing", "whole suite after every change", "python -m pytest (runs in seconds)"],
    ], caption="Testing strategy", widths=[3.3, 6.0, 6.5], size=9)

    r.h2("9.3 Test Plan")
    r.table(["Item", "Plan"], [
        ["Objective", "verify every functional requirement FR-1..FR-11 and the security NFRs"],
        ["Test items", "modules M1-M8, database schema, user interface"],
        ["Environment", "macOS (Apple Silicon, 18 GB), Python 3.13, Chrome; same suite runs on Windows/Linux"],
        ["Entry criteria", "code of the increment complete; previous tests passing"],
        ["Exit criteria", "all automated tests pass; no open high-severity defect"],
        ["Test data", "synthetic consultations (English text), real recorded Hindi consultations, malicious inputs"],
        ["Deliverables", "test code (tests/), JUnit XML result, this chapter"],
    ], caption="Test plan", widths=[3.3, 12.5], size=9.5)

    r.h2("9.4 Unit Test Cases and Results")
    r.table(["ID", "Module", "Test case", "Input", "Expected result", "Result"],
            [[k.upper().replace("UT", "UT-"), *v, res.get(k, ("Not run",))[0]] for k, v in sorted(UNIT.items())],
            caption="Unit test cases", widths=[1.3, 1.5, 3.6, 3.9, 4.1, 1.4], size=8)
    r.h2("9.5 System Test Cases and Results")
    r.table(["ID", "Type", "Test case", "Input / action", "Expected result", "Result"],
            [[k.upper().replace("ST", "ST-"), *v, res.get(k, ("Not run",))[0]] for k, v in sorted(SYSTEM.items())],
            caption="Integration, system and security test cases", widths=[1.3, 1.8, 3.3, 4.0, 4.0, 1.4], size=8)
    total = F["tests_total"]
    r.para(
        f"**Test report summary:** {total} automated test executions ({len(UNIT) + len(SYSTEM)} test cases, some parametrised "
        f"with several inputs) - {F['tests_passed']} passed, {total - F['tests_passed']} failed. "
        f"{passed} of {len(UNIT) + len(SYSTEM)} test cases passed in the final run. The suite is run "
        "with `python -m pytest -v`.")

    m = measurements()
    r.h2("9.6 Performance Testing")
    perf = m.get("performance", [])
    if perf:
        r.para(
            f"Processing times were measured on the development machine ({m.get('machine', 'laptop')}) "
            "with real recorded consultations. Times are wall-clock seconds recorded by the pipeline.")
        r.table(["Recording", "Audio", "Model", "Transcribe", "Translate", "Analyse", "Report", "Total",
                 "Real-time factor"],
                [[p["label"], f"{p['duration']:.0f} s", p["model"], f"{p['transcribe']:.1f}",
                  f"{p['translate']:.1f}", f"{p['analyse'] * 1000:.1f} ms", f"{p['report'] * 1000:.1f} ms",
                  f"{p['total']:.1f}", f"{p['total'] / p['duration']:.2f}"] for p in perf],
                caption="Measured processing times (seconds)",
                widths=[2.5, 1.4, 1.8, 1.7, 1.6, 1.5, 1.4, 1.5, 2.2], size=8.5)
    if m.get("typed_seconds") is not None:
        r.para(f"A typed consultation (no speech stages) completes in under **{m['typed_seconds']:.2f} s** of "
               "processing time including database writes, comfortably meeting NFR-1 (< 2 s).")
    for note in m.get("performance_notes", []):
        r.para(note)

    r.h2("9.7 User Acceptance Testing")
    r.para(
        "User acceptance testing was planned as guided sessions in which a doctor records or uploads "
        "a consultation, reviews the generated report and completes the checklist below. Record the "
        "outcome of each session in the last column.")
    r.table(["#", "Acceptance criterion", "Outcome / remarks"], [
        ["1", "Can create a consultation without help within 1 minute", ""],
        ["2", "Report sections are in the expected order and easy to read", ""],
        ["3", "Chief complaints and durations are correct", ""],
        ["4", "Medicines, schedule (M-A-N) and duration are correct", ""],
        ["5", "Denied symptoms do not appear as complaints", ""],
        ["6", "ICD-10 / RxNorm codes are appropriate", ""],
        ["7", "PDF and print output are acceptable for the patient file", ""],
        ["8", "Processing time is acceptable for clinic use", ""],
    ], caption="User acceptance checklist", widths=[0.8, 9.0, 6.0], size=9.5)

    r.h2("9.8 Debugging and Code Improvement")
    r.para("The most important problems identified during development, testing and review of the prototype, and the improvements made:")
    r.table(["#", "Problem identified", "Cause", "Improvement"], [[str(i)] + row[1:] for i, row in enumerate([
        ["1", "Whisper crashed: open() got an unexpected keyword 'metadata_errors'",
         "PyAV 19 removed a parameter used by faster-whisper 1.2", "pinned av>=14,<16 in requirements.txt; documented in README"],
        ["2", "Garbled Hindi transcript with repeated phrases on a 7-minute noisy recording (small model)",
         "small model + conditioning on previous text causes hallucination loops",
         "condition_on_previous_text=False, VAD filter, beam size 5, configurable larger model"],
        ["3", "\"blood sugar test\" coded as diabetes", "each category matched separately; 'sugar' hit first",
         "single longest-match pass over all categories (UT-03)"],
        ["4", "\"no chest pain but headache\" marked headache as negated", "negation window crossed the conjunction",
         "negation scope ends at but/however/although (UT-02)"],
        ["5", "Prototype: any visitor could read every report", "no authentication or ownership checks",
         "M1 login + RBAC + per-doctor ownership checks (ST-01, ST-09)"],
        ["6", "Prototype: reports disappeared after restart", "status and data held in a Python dict / loose files",
         "normalised database, results saved after every stage, start-up recovery (ST-20)"],
        ["7", "Prototype: file path taken from request parameter", "path traversal possible",
         "server-generated UUID names, path resolution check (UT-17)"],
        ["8", "Two simultaneous uploads slowed both drastically", "two Whisper decodes competing for CPU",
         "module-wide inference lock and bounded worker pool"],
        ["9", "PDF table rows overlapped with long medicine names", "fixed row height",
         "row height computed from wrapped text, page break before overflowing row"],
        ["10", "Inline JavaScript blocked after adding CSP", "CSP forbids inline scripts (intended)",
         "all JS moved to static/js/app.js; Bootstrap bundled locally"],
        ["11", "System test: cetirizine shown with Dolo's dose (650 mg, 1-1-1)",
         "dosage parsed from the whole sentence, first match used for every medicine",
         "dosage parsed from the clause up to the next medicine; shared duration/meal from the end (UT-21)"],
        ["12", "System test: 'dengue NS1 test' produced a dengue diagnosis", "disease name matched without context",
         "disease/symptom followed by test/report/level is recorded as a TEST (UT-22)"],
        ["13", "System test: 'come back after 3 days' tagged as anatomy 'back'", "ambiguous lexicon term",
         "'back' replaced by 'lower back'; BP removed from tests as it is a vital sign (UT-23)"],
        ["14", "Entities tab showed denied findings like real ones", "negation not persisted in the database",
         "column medical_entities.is_negated added and shown as a badge (ST-06)"],
        ["15a", "System test: 'ondansetron if needed' inherited metronidazole's 5 days; 'temperature is 100 F' listed as a complaint",
         "shared duration applied to every medicine; vital sign in symptom lexicon",
         "shared instructions only for medicines without their own schedule; 'temperature' removed from symptoms (UT-25)"],
        ["15", "Real recording: 'If they have a fever...' and 'in case the cough increases' listed as complaints",
         "advice about warning signs looks like a finding", "ConText-style hypothetical cues (if, in case, whenever) [27]; "
         "such findings go to the notes as warning signs (UT-24)"],
        ["16", "Real recording: 'supplement for COVID-19 drops' coded as COVID-19",
         "speech-recognition error on noisy audio (probably 'vitamin D3 drops'); the NLP coded the text faithfully",
         "not fixable in the NLP; kept as a documented limitation - reason for the mandatory doctor review and the "
         "visible transcript next to the report"],
    ], 1)], caption="Defects found and code improvements", widths=[0.7, 4.6, 4.8, 5.7], size=8.5)
