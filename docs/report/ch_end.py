"""Chapter 11 Future scope & conclusion, bibliography, appendices."""
from .facts import FACTS as F, ROOT

BIBLIOGRAPHY = [
    'Speechmatics, "AI for medical transcription: The ultimate guide to healthcare speech recognition," Speechmatics Blog, 2025.',
    'Reverie, "The future of Indian healthcare: How speech recognition is revolutionizing medical documentation," Reverie Blog, Sep. 2024.',
    'DeepScribe, "Enhancing multilingual patient visits with AI," DeepScribe Blog, 2024.',
    'Indira Gandhi National Open University, "Project Guidelines for Master of Computer Applications (MCSP-232)," SOCIS, IGNOU, New Delhi, July 2025 & January 2026.',
    'A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavey and I. Sutskever, "Robust speech recognition via large-scale weak supervision," in Proc. 40th Int. Conf. Machine Learning (ICML), 2023, pp. 28492-28518.',
    'SYSTRAN, "faster-whisper: Faster Whisper transcription with CTranslate2," GitHub repository, 2024. [Online]. Available: https://github.com/SYSTRAN/faster-whisper',
    'Centers for Disease Control and Prevention, National Center for Health Statistics, "ICD-10-CM: International Classification of Diseases, Tenth Revision, Clinical Modification," 2025.',
    'U.S. National Library of Medicine, "RxNorm," 2025. [Online]. Available: https://www.nlm.nih.gov/research/umls/rxnorm/',
    'W. W. Chapman, W. Bridewell, P. Hanbury, G. F. Cooper and B. G. Buchanan, "A simple algorithm for identifying negated findings and diseases in discharge summaries," Journal of Biomedical Informatics, vol. 34, no. 5, pp. 301-310, 2001.',
    'Amazon Web Services, "Amazon Comprehend Medical Developer Guide," 2025.',
    'Anthropic, "Claude API documentation," 2026. [Online]. Available: https://docs.anthropic.com',
    'Pallets Projects, "Flask documentation (3.1)," 2025. [Online]. Available: https://flask.palletsprojects.com',
    'OWASP Foundation, "OWASP Top 10: 2021," 2021. [Online]. Available: https://owasp.org/Top10/',
    'C. Percival, "Stronger key derivation via sequential memory-hard functions," BSDCan, 2009.',
    'Python Cryptographic Authority, "Fernet (symmetric encryption) - cryptography documentation," 2025.',
    'Government of India, "The Digital Personal Data Protection Act, 2023," Ministry of Law and Justice, 2023.',
    'U.S. Department of Health and Human Services, "HIPAA Security Rule, 45 CFR Part 164, Subpart C."',
    'IEEE, "IEEE Recommended Practice for Software Requirements Specifications," IEEE Std 830-1998, 1998.',
    'R. S. Pressman and B. R. Maxim, Software Engineering: A Practitioner\'s Approach, 9th ed. New York: McGraw-Hill, 2020.',
    'B. W. Boehm, Software Engineering Economics. Englewood Cliffs, NJ: Prentice-Hall, 1981.',
    'A. J. Albrecht and J. E. Gaffney, "Software function, source lines of code, and development effort prediction: A software science validation," IEEE Trans. Software Engineering, vol. SE-9, no. 6, pp. 639-648, 1983.',
    'SQLite Consortium, "SQLite documentation," 2025. [Online]. Available: https://www.sqlite.org/docs.html',
    'R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, 7th ed. Boston: Pearson, 2016.',
    'Bootstrap Team, "Bootstrap 5.3 documentation," 2024. [Online]. Available: https://getbootstrap.com',
    'W3C, "Content Security Policy Level 3," W3C Working Draft, 2024.',
    'Mozilla, "MediaRecorder API - MDN Web Docs," 2025.',
    'H. Harkema, J. N. Dowling, T. Thornblade and W. W. Chapman, "ConText: An algorithm for determining negation, experiencer, and temporal status from clinical reports," Journal of Biomedical Informatics, vol. 42, no. 5, pp. 839-851, 2009.',
]

GLOSSARY = [
    ("ASR", "Automatic speech recognition - converting speech audio into text."),
    ("Beam search", "Decoding method that keeps the best N partial transcripts at each step."),
    ("Blueprint", "Flask mechanism for grouping the routes of one module."),
    ("CSRF", "Cross-site request forgery - tricking a logged-in browser into submitting a request."),
    ("CSP", "Content-Security-Policy header restricting where a page may load scripts and other resources."),
    ("CTranslate2", "Inference engine for Transformer models used by faster-whisper."),
    ("Fernet", "Symmetric authenticated-encryption format (AES-128-CBC + HMAC-SHA256)."),
    ("ICD-10-CM", "Clinical modification of the WHO International Classification of Diseases, 10th revision."),
    ("Lexicon", "Dictionary of terms with their normalised concepts and codes."),
    ("M-A-N", "Morning-afternoon-night notation for medicine schedules (1-0-1)."),
    ("NegEx", "Algorithm that detects negated findings using cue words in a small window."),
    ("PHI", "Protected health information - data that identifies a patient."),
    ("Provider", "Interchangeable implementation of one AI stage (local or cloud)."),
    ("RBAC", "Role-based access control."),
    ("RxCUI", "RxNorm concept unique identifier of a drug ingredient or product."),
    ("scrypt", "Memory-hard password hashing function."),
    ("VAD", "Voice-activity detection - finding the parts of audio that contain speech."),
    ("Whisper", "Multilingual speech recognition and translation model by OpenAI."),
    ("WAL", "Write-ahead logging journal mode of SQLite."),
]

CODE_FILES = [
    "run.py", "medivoice/__init__.py", "medivoice/config.py", "medivoice/schema.sql", "medivoice/db.py",
    "medivoice/storage.py", "medivoice/auth.py", "medivoice/consultations.py", "medivoice/pipeline.py",
    "medivoice/services/speech.py", "medivoice/services/medical_nlp.py", "medivoice/services/lexicon.py",
    "medivoice/services/report_generator.py", "medivoice/services/pdf_export.py", "medivoice/reports.py",
    "medivoice/admin.py", "medivoice/static/js/app.js", "medivoice/static/css/style.css",
    "medivoice/templates/base.html", "medivoice/templates/dashboard.html",
    "medivoice/templates/consultation.html", "medivoice/templates/_report_body.html",
    "medivoice/templates/reports.html", "medivoice/templates/report_print.html",
    "medivoice/templates/_status_badge.html", "medivoice/templates/_report_inline.css",
    "medivoice/templates/error.html", "medivoice/templates/auth/login.html",
    "medivoice/templates/auth/change_password.html", "medivoice/templates/admin/users.html",
    "medivoice/templates/admin/audit.html", "medivoice/templates/admin/system.html",
    "tests/conftest.py", "tests/test_unit.py", "tests/test_system.py", "requirements.txt", ".env.example",
]


def chapter_future(r):
    r.chapter_heading("Future Scope and Conclusion")
    r.h2("11.1 Future Scope and Further Enhancement")
    r.bullets([
        ("More Indian languages", "Whisper already supports Bengali, Tamil, Telugu, Marathi, Gujarati "
         "and others; the language can be auto-detected and the lexicon extended with regional terms."),
        ("Speaker diarisation", "separate doctor and patient speech to attribute statements correctly."),
        ("Live (streaming) transcription", "show the transcript while the consultation is in progress."),
        ("Report editing and templates per specialty", "let doctors edit sections before sign-off and "
         "choose templates for paediatrics, dentistry, gynaecology, etc."),
        ("Full terminology services", "load the complete ICD-10-CM and RxNorm releases (or SNOMED CT) "
         "into the database with fuzzy matching, instead of the curated subset."),
        ("EHR / ABDM integration", "export reports as HL7 FHIR resources and link to the Ayushman Bharat "
         "Digital Mission health ID."),
        ("Analytics dashboard", "de-identified statistics of frequent diagnoses and prescriptions."),
        ("Mobile app", "record on a phone and upload directly to the clinic server."),
        ("Multi-factor authentication and data-retention policies", "TOTP second factor; automatic "
         "deletion of audio after a configurable period."),
        ("GPU and server deployment", "Docker image, PostgreSQL, task queue (Celery/RQ) for many "
         "concurrent users."),
        ("Improved AI models", "fine-tuning Whisper on Indian medical speech; local large language "
         "models for narrative summaries without cloud access."),
    ])
    r.h2("11.2 Conclusion")
    r.para(
        "MediVoice meets the objectives set in the synopsis. A doctor can upload, record or type a "
        "Hindi or English consultation and, after automatic transcription, translation and medical "
        "analysis, obtain a structured English report with ICD-10-CM and RxNorm codes, which can be "
        "reviewed, printed and downloaded as PDF, JSON or HTML. The design follows the IGNOU guidelines "
        "and the evaluator's suggestions: DFDs, ERD, data dictionary, database tables and modules use "
        "one consistent set of names and are explicitly mapped to one another.")
    r.para(
        "When the cloud account of the first prototype was closed, the provider-based architecture "
        "allowed the system to run entirely on a local computer without changing its functions, which "
        "also removed running costs and kept patient data inside the clinic. Security - authentication, "
        "role-based access, encryption, PHI masking and an append-only audit trail - is built into every "
        f"layer and verified, together with the functional behaviour, by {F['tests_total']} automated tests. "
        "The project gave practical experience across the whole software life cycle: requirements, "
        "structured and object-oriented design, database normalisation, speech and language processing, "
        "secure web development, testing and project management.")


def bibliography(r):
    r.unnumbered_heading("Bibliography")
    r.para("References are given in IEEE format.")
    for i, ref in enumerate(BIBLIOGRAPHY, 1):
        p = r.doc.add_paragraph()
        p.paragraph_format.left_indent = r.doc.styles["Normal"].font.size * 2
        p.paragraph_format.first_line_indent = -r.doc.styles["Normal"].font.size * 2
        r._rich(p, f"[{i}]  {ref}")


def appendix_manual(r):
    r.unnumbered_heading("Appendix B - Installation and User Manual")
    r.h2("B.1 Installation")
    r.bullets([
        "Install Python 3.10-3.13 (python.org) and Git.",
        f"Download the project: `git clone {F['github']}.git` and `cd MediVoice`.",
        "Create a virtual environment: `python -m venv .venv`, then activate it "
        "(`source .venv/bin/activate` on macOS/Linux, `.venv\\Scripts\\activate` on Windows).",
        "Install the dependencies: `pip install -r requirements.txt`.",
        "Optionally copy `.env.example` to `.env` and adjust (e.g. WHISPER_MODEL, ADMIN_PASSWORD).",
        "Download the speech model once: `flask --app medivoice download-model`.",
        "Start: `python run.py` and open http://127.0.0.1:5000 in a browser.",
        "Run the tests: `python -m pytest -v`.",
    ], numbered=True)
    r.h2("B.2 Using the system")
    r.bullets([
        "First login: use the administrator e-mail and the password printed in the terminal on first "
        "start; change it via the user menu > Change password.",
        "Create doctor accounts: Administration > Users > Create user.",
        "New consultation: on the Dashboard optionally enter patient name, age and gender; choose "
        "Upload (drag a file), Record (click the microphone, click again to stop) or Type text; click "
        "Generate medical report.",
        "Follow progress: the consultation page shows the four stages; the page opens the report "
        "automatically when finished.",
        "Review: read the report, check the Transcript and Coded entities tabs, then click Mark reviewed.",
        "Output: PDF, JSON, HTML buttons download the report; Print opens a printable A4 view.",
        "History: Reports > search by patient ID or name, filter by status and date.",
        "Failed processing: open the consultation and click Retry processing.",
        "Audit: Administration > Audit trail, filter by action.",
    ], numbered=True)


def appendix_glossary(r):
    r.unnumbered_heading("Appendix C - Glossary")
    r.table(["Term", "Meaning"], [list(g) for g in GLOSSARY], widths=[3.5, 12.3], size=10)


def appendix_code(r):
    r.unnumbered_heading("Appendix A - Complete Project Coding")
    r.para(
        "The complete source code of the application, the database script and the automated tests "
        f"follows (third-party libraries in static/vendor are omitted). It is also available at {F['github']}.")
    for rel in CODE_FILES:
        path = ROOT / rel
        if not path.exists():
            continue
        r.h3(rel)
        r.code(path.read_text(encoding="utf-8"), size=7)
