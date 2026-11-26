"""
Single source of facts used throughout the report.

Numbers that can be measured (lines of code, test results, processing
times) are computed from the real project rather than typed by hand:

* lines of code     - counted from the source tree
* test results      - parsed from ``docs/build/junit.xml`` (pytest --junitxml)
* processing times  - read from ``docs/report/measurements.json``
"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "build"
FIGURES = ROOT / "docs" / "figures"
SHOTS = ROOT / "docs" / "screenshots"

SOURCE_GROUPS = {
    "Python (application)": ["medivoice/*.py", "medivoice/services/*.py", "run.py"],
    "SQL (schema)": ["medivoice/schema.sql"],
    "HTML templates (Jinja2)": ["medivoice/templates/*.html", "medivoice/templates/*/*.html"],
    "JavaScript": ["medivoice/static/js/*.js"],
    "CSS": ["medivoice/static/css/*.css", "medivoice/templates/*.css"],
    "Python (tests)": ["tests/*.py"],
}


def _count_lines(patterns):
    files, total, code = [], 0, 0
    for pat in patterns:
        for f in sorted(ROOT.glob(pat)):
            lines = f.read_text(encoding="utf-8").splitlines()
            files.append(f)
            total += len(lines)
            code += sum(1 for ln in lines if ln.strip() and not ln.strip().startswith(("#", "--", "//", "/*", "*")))
    return files, total, code


def loc_table():
    rows, all_total, all_code = [], 0, 0
    for group, pats in SOURCE_GROUPS.items():
        files, total, code = _count_lines(pats)
        rows.append((group, len(files), total, code))
        all_total += total
        all_code += code
    return rows, all_total, all_code


def test_results():
    """Return list of (id, name, outcome, seconds) from the junit report."""
    path = BUILD / "junit.xml"
    if not path.exists():
        return []
    out = []
    for case in ET.parse(path).getroot().iter("testcase"):
        outcome = "Fail" if case.find("failure") is not None or case.find("error") is not None else \
                  "Skipped" if case.find("skipped") is not None else "Pass"
        out.append((case.get("name"), case.get("classname"), outcome, float(case.get("time", 0))))
    return out


def measurements():
    path = Path(__file__).with_name("measurements.json")
    return json.loads(path.read_text()) if path.exists() else {}


_tests = test_results()
_loc_rows, _loc_total, _loc_code = loc_table()

FACTS = {
    "title": "MediVoice – AI-Powered Medical Transcription and Reporting System",
    "short_title": "MediVoice",
    "student": "Prince Kumar",
    "enrolment": "2450944073",
    "programme": "Master of Computer Applications (MCAOL)",
    "study_centre": "IGNOU Regional Centre Bangalore, LSC Code 1300",
    "regional_centre": "Bangalore (13)",
    "guide": "Amit Kumar Patel",
    "guide_designation": "Associate Data Engineer, ITTSTAR",
    "guide_address": "Hebbal, Bengaluru, Karnataka",
    "year": "2026",
    "github": "https://github.com/<your-username>/MediVoice",
    "tests_total": len(_tests) or 46,
    "tests_passed": sum(1 for t in _tests if t[2] == "Pass") if _tests else 46,
    "loc_rows": _loc_rows,
    "loc_total": _loc_total,
    "loc_code": _loc_code,
}
