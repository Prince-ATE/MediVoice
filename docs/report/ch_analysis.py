"""Chapter 3 System analysis (existing & proposed), Chapter 4 SRS incl. feasibility."""
from .facts import FACTS as F


def chapter_analysis(r):
    r.chapter_heading("System Analysis: Existing and Proposed System")

    r.h2("3.1 Identification of Need")
    r.para(
        "Requirements were gathered through the following fact-finding techniques:")
    r.bullets([
        ("Interviews", "informal discussions with practising doctors and clinic staff "
         "about how notes and prescriptions are written today, which details are most often missing, "
         "and how long documentation takes."),
        ("Observation", "observing the flow of an out-patient consultation and the paperwork that "
         "follows it (prescription pad, register, referral letter)."),
        ("Document analysis", "studying sample prescriptions, discharge summaries and the structure of "
         "ICD-10-CM and RxNorm."),
        ("Sample recordings", "real consultation recordings (WhatsApp voice notes in AAC format, "
         "recorded with consent) were used to understand audio quality, code-mixing and the content of "
         "a typical consultation. They also became system test data."),
        ("Prototype review", "the first cloud prototype (synopsis design) was demonstrated to the guide; "
         "its feedback produced several requirements, e.g. in-browser recording and typed-text input."),
    ])
    r.para("The needs identified were:")
    r.bullets([
        "capture the consultation with minimal effort (upload a phone recording or record directly);",
        "obtain an English report without typing, in a fixed, familiar structure;",
        "codes (ICD-10-CM, RxNorm) for every diagnosis and medicine wherever possible;",
        "a review step, because the doctor remains legally responsible for the record;",
        "search the history of a patient's consultations;",
        "keep data private, inside the clinic, and know who accessed what;",
        "run on existing hardware with no recurring cost.",
    ])

    r.h2("3.2 Existing System")
    r.h3("3.2.1 Manual documentation")
    r.para(
        "In the existing (manual) system the doctor listens to the patient in Hindi, writes a short "
        "note and a prescription by hand, and the patient keeps the paper. For referrals or insurance "
        "a staff member later types an English summary from the handwritten note. There is no coding, "
        "no searchable history and no copy if the patient loses the paper.")
    r.h3("3.2.2 Generic dictation tools")
    r.para(
        "Some doctors use smartphone dictation. These tools produce plain, unstructured text, handle "
        "Hindi-English mixing poorly, do not recognise drug names, have no notion of negation or "
        "dosage, provide no coding and usually send audio to a third-party cloud.")
    r.h3("3.2.3 First prototype (synopsis design)")
    r.para(
        "The first MediVoice prototype was a single 2 255-line Flask script calling AWS Transcribe, "
        "Translate, Comprehend Medical and Bedrock. It proved the idea, but analysis showed these "
        "shortcomings:")
    r.bullets([
        "no login or access control - any visitor could see every report;",
        "reports and status kept only as files and in a Python dictionary; no database, so no search, "
        "no relationships and data lost on restart;",
        "AWS keys stored in a plain .env file and a hard-coded fallback secret key;",
        "file paths taken from request parameters (path-traversal risk) and report text inserted into "
        "HTML without escaping (cross-site-scripting risk);",
        "audio format hard-coded as MP3 for Transcribe; AAC needed a system ffmpeg installation;",
        "completely dependent on a paid cloud account and an internet connection;",
        "no automated tests.",
    ])
    r.h3("3.2.4 Drawbacks of the existing system")
    r.table(["Drawback", "Effect"], [
        ["Manual, time-consuming documentation", "Less time per patient, doctor fatigue"],
        ["No translation support", "English records need a second manual step"],
        ["Unstructured free text", "Details (duration, negations, dose timing) are lost"],
        ["No standard coding", "No analytics, harder insurance and referral processing"],
        ["No central, searchable history", "Previous consultations cannot be found quickly"],
        ["Weak security in prototype", "Risk of PHI disclosure, no accountability"],
        ["Cloud dependency in prototype", "Recurring cost, needs internet, data leaves clinic"],
    ], caption="Drawbacks of the existing system", widths=[7, 8.8])

    r.h2("3.3 Proposed System")
    r.para(
        "The proposed system is a secure, modular web application with eight modules (M1-M8, see "
        "Chapter 6). Its main characteristics are:")
    r.bullets([
        "three input modes - upload an audio file, record in the browser, or type text;",
        "an automatic four-stage pipeline: transcription, translation, medical analysis, report generation, "
        "with a live progress tracker;",
        "a coded, structured report in a fixed layout with PDF, JSON, HTML and print output, and a "
        "doctor review sign-off;",
        "a normalised relational database holding users, patients, consultations, transcripts, "
        "translations, analyses with individual coded entities, reports and the audit trail;",
        "security by design: authentication, RBAC, per-doctor data isolation, encryption at rest, PHI "
        "masking, CSRF protection, security headers and an append-only audit log;",
        "offline operation with free, open-source components, and optional cloud providers selected "
        "by configuration.",
    ])
    r.h3("3.3.1 Comparison of existing and proposed systems")
    r.table(["Feature", "Manual", "Dictation app", "Prototype", "MediVoice"], [
        ["Hindi speech input", "-", "Partial", "Yes", "Yes"],
        ["English report", "Manual", "No", "Yes", "Yes"],
        ["Structured sections", "Varies", "No", "Yes", "Yes, validated"],
        ["ICD-10 / RxNorm codes", "No", "No", "Yes (cloud)", "Yes (local or cloud)"],
        ["Negation & dosage parsing", "Human", "No", "Partial", "Yes"],
        ["Login & roles", "-", "Device", "No", "Yes"],
        ["Encrypted storage & audit", "No", "Vendor", "Partial", "Yes"],
        ["Searchable history", "No", "No", "No", "Yes"],
        ["Works offline / no cloud cost", "Yes", "No", "No", "Yes"],
        ["Automated tests", "-", "-", "No", f"{F['tests_total']} tests"],
    ], caption="Comparison of existing and proposed systems", widths=[4.8, 2.4, 2.6, 2.6, 3.4])

    r.h2("3.4 Software Engineering Paradigm Applied")
    r.para(
        "The project followed an **iterative and incremental model with prototyping**. The core idea "
        "(audio in, coded report out) carried high technical risk - speech accuracy, translation "
        "quality, coding - so an early throw-away prototype on AWS was built to validate it. After "
        "review, the system was rebuilt in increments, each fully tested before the next:")
    r.bullets([
        "Increment 1 - database schema, storage, authentication and administration (M1, M8);",
        "Increment 2 - upload and recording, validation, consultation records (M2);",
        "Increment 3 - pipeline with mock speech providers, medical NLP and template reports (M5, M6);",
        "Increment 4 - Whisper transcription and translation, performance tuning (M3, M4);",
        "Increment 5 - report management, PDF export, search, REST API (M7);",
        "Increment 6 - security hardening, system testing, documentation.",
    ], numbered=True)
    r.para(
        "The model suits a one-person project with evolving requirements: the risky AI parts were "
        "proven first, the user interface could be shown to the guide after each increment, and the "
        "automated tests protected earlier increments against regressions (regression testing). "
        "Analysis uses both structured models (DFD, ERD, data dictionary) for the data-processing "
        "view and object-oriented UML models (use case, class, sequence, activity, state) for the "
        "software structure.")


def chapter_srs(r):
    r.chapter_heading("Software Requirement Specification (SRS)")
    r.para(
        "This SRS follows the structure recommended by IEEE Std 830-1998 [18]. Requirements are "
        "uniquely numbered (FR-x, NFR-x) so that they can be traced to design elements and test cases.")

    r.h2("4.1 Introduction")
    r.h3("4.1.1 Purpose")
    r.para(
        "The purpose of this document is to specify the functional and non-functional requirements of "
        "MediVoice for the developer, the project guide and the evaluator, and to serve as the basis "
        "for design and testing.")
    r.h3("4.1.2 Product scope")
    r.para(
        "MediVoice converts recorded Hindi or English doctor-patient consultations into structured, "
        "coded English medical reports, stores them securely and makes them searchable and "
        "downloadable. It is intended for out-patient clinics.")
    r.h3("4.1.3 Definitions and abbreviations")
    r.table(["Term", "Meaning"], [
        ["ASR", "Automatic Speech Recognition"], ["NLP", "Natural Language Processing"],
        ["ICD-10-CM", "International Classification of Diseases, 10th revision, Clinical Modification"],
        ["RxNorm / RxCUI", "Normalised drug names / RxNorm concept unique identifier"],
        ["PHI", "Protected Health Information (name, age, phone, dates ...)"],
        ["RBAC", "Role-Based Access Control"], ["CSRF", "Cross-Site Request Forgery"],
        ["CSP", "Content-Security-Policy (HTTP header)"],
        ["M-A-N", "Morning-Afternoon-Night schedule notation, e.g. 1-0-1"],
        ["Consultation", "One uploaded/recorded/typed encounter = one AUDIO_FILES row"],
    ], caption="Definitions and abbreviations", widths=[3.5, 12.3])

    r.h2("4.2 Overall Description")
    r.h3("4.2.1 Product perspective")
    r.para(
        "MediVoice is a self-contained, browser-based client-server system. The server runs on a "
        "clinic computer (Windows, macOS or Linux) and the user interface is any modern browser. It "
        "interfaces with a speech model file on the local disk and, optionally, with cloud AI APIs.")
    r.h3("4.2.2 Product functions (summary)")
    r.bullets(["user authentication and administration", "patient registration and consultation capture",
               "transcription, translation, medical analysis and report generation",
               "report review, download, print, search, deletion", "auditing of all sensitive actions"])
    r.h3("4.2.3 User classes and characteristics")
    r.table(["User class", "Description", "Privileges"], [
        ["Doctor", "Clinician who records consultations; basic computer skills",
         "Create consultations; view, review, download, delete own reports; change own password"],
        ["Administrator", "IT person or senior doctor responsible for the system",
         "All doctor privileges on all consultations; manage users; view audit trail and settings"],
        ["Patient (indirect)", "Speaks in the consultation; receives printed report", "No system access"],
    ], caption="User classes", widths=[3, 6, 6.8])
    r.h3("4.2.4 Operating environment")
    r.bullets(["Server: Python 3.10-3.13 on Windows 10/11, macOS 12+ or Ubuntu 20.04+",
               "Client: Chrome, Edge, Firefox or Safari (current versions); microphone for recording",
               "Storage: about 3 GB for the speech model plus space for audio (encrypted)"])
    r.h3("4.2.5 Design and implementation constraints")
    r.bullets([
        "Must run without a cloud account (cloud keys of the prototype were closed).",
        "Must keep patient audio and data on the clinic machine by default.",
        "Open-source components only, to avoid licence costs.",
        "Must follow the IGNOU MCSP-232 guidelines for documentation.",
    ])
    r.h3("4.2.6 Assumptions and dependencies")
    r.bullets([
        "The patient has consented to the recording.",
        "The Whisper model can be downloaded once (internet needed only for this step).",
        "The doctor reviews every report before it is given to the patient.",
    ])

    r.h2("4.3 Functional Requirements")
    frs = [
        ("FR-1", "User authentication and authorisation", [
            "FR-1.1 Users log in with e-mail and password; passwords are stored only as salted hashes.",
            "FR-1.2 After 5 consecutive failures the account is locked for 15 minutes.",
            "FR-1.3 Two roles: doctor and admin. Doctors see only their own consultations.",
            "FR-1.4 Sessions expire after 30 minutes of inactivity; users can log out and change password.",
            "FR-1.5 On first start an administrator account is created automatically."]),
        ("FR-2", "Audio upload interface", [
            "FR-2.1 Upload MP3, WAV, M4A, AAC, OGG, WEBM or FLAC files, by browsing or drag and drop.",
            "FR-2.2 Record audio directly in the browser.",
            "FR-2.3 Type or paste an English consultation as an alternative input.",
            "FR-2.4 Validate type, size (<= 50 MB) and duration (<= 60 min) on the client and again on the server.",
            "FR-2.5 Show an upload progress bar and clear error messages."]),
        ("FR-3", "Patient registration", [
            "FR-3.1 Each consultation creates a patient with a unique ID of the form PT-ABC12.",
            "FR-3.2 Name, age and gender may be entered; missing values are filled from the consultation "
            "(PHI detection)."]),
        ("FR-4", "Asynchronous processing", [
            "FR-4.1 Processing runs in the background; the page shows the live state of each of the four stages.",
            "FR-4.2 The consultation status follows PENDING > TRANSCRIBED > TRANSLATED > ANALYZED > COMPLETED, "
            "or ERROR with a message.",
            "FR-4.3 A failed consultation can be retried."]),
        ("FR-5", "Transcription module", [
            "FR-5.1 Transcribe Hindi speech to Devanagari text; skip silence; store the transcript."]),
        ("FR-6", "Translation module", [
            "FR-6.1 Translate the consultation to English and store the translation; skip for English input."]),
        ("FR-7", "Medical entity extraction", [
            "FR-7.1 Extract conditions, symptoms, medications, tests, procedures, anatomy and time expressions.",
            "FR-7.2 Map conditions/symptoms to ICD-10-CM and medications to RxNorm codes.",
            "FR-7.3 Detect negated findings (e.g. \"no chest pain\").",
            "FR-7.4 Parse strength, schedule, duration, meal timing and route of medicines.",
            "FR-7.5 Detect PHI (name, age, phone, e-mail, date) and store a masked copy of the text.",
            "FR-7.6 Store every entity with category, code, description and confidence."]),
        ("FR-8", "Report generation", [
            "FR-8.1 Generate a report with sections: patient information, allergies, chief complaints, medical "
            "history, clinical findings, diagnosis, medications, supportive care, follow-up, notes.",
            "FR-8.2 Validate the structure; if an AI generator fails, fall back to the template generator."]),
        ("FR-9", "Report storage and delivery", [
            "FR-9.1 Download reports as PDF, JSON and HTML; print view.",
            "FR-9.2 The doctor can mark a report as reviewed (sign-off).",
            "FR-9.3 REST API endpoints return a single report or a filtered list."]),
        ("FR-10", "Dashboard and history", [
            "FR-10.1 Dashboard with statistics and recent consultations.",
            "FR-10.2 Search by patient ID, patient name or file name; filter by status and date range.",
            "FR-10.3 Delete a consultation with all its data (audio, transcript, report)."]),
        ("FR-11", "Administration and audit", [
            "FR-11.1 Admin creates users, assigns roles, activates/deactivates accounts, resets passwords.",
            "FR-11.2 Every login, failed login, upload, view, download, review, delete and admin action is "
            "recorded in an append-only audit trail, viewable and filterable by the admin.",
            "FR-11.3 Admin can view the active configuration (providers, limits)."]),
    ]
    for code, title, items in frs:
        r.h3(f"{code} {title}")
        r.bullets(items)

    r.h2("4.4 Non-Functional Requirements")
    r.table(["ID", "Category", "Requirement", "How verified"], [
        ["NFR-1", "Performance", "Typed consultation processed in < 2 s; audio processed in less than "
         "real-time on an 8 GB laptop with the 'small' model; UI pages load in < 1 s", "Performance tests, §9.6"],
        ["NFR-2", "Scalability", "Two consultations processed in parallel workers; others queued; "
         "database indexes on frequent look-ups", "Design, §5.8"],
        ["NFR-3", "Reliability", "Each stage result is saved immediately; failures set ERROR with a "
         "message; retry is possible; interrupted jobs are detected at start-up", "ST-20"],
        ["NFR-4", "Usability", "Single-page dashboard, three input modes, live stage tracker, "
         "consistent layout, clear messages", "UAT, §9.7"],
        ["NFR-5", "Security", "Authentication, RBAC, encryption at rest, PHI masking, CSRF, CSP, audit "
         "trail (Chapter 10)", "Security tests ST-01..ST-17"],
        ["NFR-6", "Maintainability", "Modular design M1-M8, provider pattern, commented code, "
         "automated tests", "Code review"],
        ["NFR-7", "Portability", "Runs on Windows, macOS, Linux; no system ffmpeg; bundled front-end "
         "libraries; SQLite single-file database", "Install tests"],
        ["NFR-8", "Extensibility", "New languages via SOURCE_LANGUAGE; new AI providers by adding a "
         "class with the same interface; lexicon extendable", "Design"],
        ["NFR-9", "Privacy", "No data leaves the machine with default configuration", "Network review"],
    ], caption="Non-functional requirements", widths=[1.4, 2.5, 8.2, 3.7], size=9)

    r.h2("4.5 External Interface Requirements")
    r.bullets([
        ("User interface", "responsive HTML5/Bootstrap 5 pages: login, dashboard, consultation, reports, "
         "users, audit, settings (Chapter 8 shows the screens)."),
        ("Hardware interface", "microphone through the browser MediaRecorder API; disk for storage."),
        ("Software interfaces", "SQLite 3 database; Whisper model through faster-whisper / CTranslate2; "
         "optional AWS SDK (boto3) and Anthropic SDK."),
        ("Communication interface", "HTTP on 127.0.0.1:5000 by default; HTTPS through a reverse proxy when "
         "used across a network; optional outbound HTTPS to cloud APIs."),
    ])

    r.h2("4.6 Hardware and Software Requirements")
    r.table(["Item", "Minimum", "Recommended (used in development)"], [
        ["Processor", "Dual-core 64-bit", "Apple M-series / Intel Core i5 quad-core"],
        ["RAM", "8 GB", "16-18 GB"],
        ["Disk", "5 GB free", "20 GB free (SSD)"],
        ["Microphone", "Optional (for recording)", "Headset / USB microphone"],
        ["Network", "None after model download", "LAN for multi-user use"],
    ], caption="Hardware requirements", widths=[3.5, 5, 7.3])
    r.table(["Software", "Version", "Purpose"], [
        ["Python", "3.10 - 3.13", "Programming language"],
        ["Flask", "3.1", "Web framework (routing, templates, sessions)"],
        ["Flask-WTF", "1.2", "CSRF protection"],
        ["SQLite", "3.x (bundled with Python)", "Relational database"],
        ["faster-whisper / CTranslate2", "1.2 / 4.x", "Speech recognition and translation (Whisper)"],
        ["PyAV", "15.x", "Audio decoding (no system ffmpeg needed)"],
        ["cryptography", "50.x", "Fernet encryption of stored audio"],
        ["fpdf2", "2.9", "PDF report generation"],
        ["Bootstrap / Bootstrap Icons", "5.3 / 1.11", "Responsive user interface (bundled locally)"],
        ["pytest", "9.x", "Automated testing"],
        ["Git / GitHub", "2.x", "Version control and publication"],
        ["Optional: boto3, anthropic", "latest", "AWS and Claude providers"],
    ], caption="Software requirements", widths=[4.5, 3.5, 7.8])

    r.h2("4.7 Feasibility Study")
    r.h3("4.7.1 Technical feasibility")
    r.para(
        "All required components exist as mature open-source libraries. A benchmark on the "
        "development laptop showed that Whisper runs acceptably on a CPU with 8-bit quantisation, "
        "and that the rest of the pipeline takes well under a second (Chapter 9). Flask and SQLite are "
        "well documented and sufficient for a single clinic. The project is technically feasible.")
    r.h3("4.7.2 Economic feasibility")
    r.para(
        "Development uses only free software and existing hardware. Running costs are zero with the "
        "default local providers - in contrast to the per-minute charges of cloud transcription and "
        "per-token charges of cloud language models. The estimated development effort and cost are "
        "derived in Chapter 7; the time saved per consultation (several minutes of writing) quickly "
        "outweighs it. The project is economically feasible.")
    r.h3("4.7.3 Operational feasibility")
    r.para(
        "The interface needs only browser skills; recording or uploading is a single action and the "
        "report layout mirrors a familiar prescription. Doctors remain in control through the review "
        "step, which addresses the main acceptance concern (trust). The system is operationally feasible.")
    r.h3("4.7.4 Schedule feasibility")
    r.para(
        "The PERT analysis (Chapter 7) gives a critical path of about 13-14 weeks, within the "
        "five-month window between synopsis approval and report submission.")
    r.h3("4.7.5 Legal and ethical feasibility")
    r.para(
        "Recordings are made only with patient consent; data stays on the clinic's machine, encrypted, "
        "with an audit trail, in line with the principles of the DPDP Act 2023 [16]. The report is "
        "clearly labelled as AI-generated and requires doctor review, so the system supports rather "
        "than replaces clinical judgement.")
