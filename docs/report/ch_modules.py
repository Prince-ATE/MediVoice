"""Chapter 6 Module description."""

MODULE_DETAILS = [
    {
        "id": "M1", "name": "Authentication & Authorisation", "process": "P1", "files": "auth.py",
        "purpose": "Identify users, protect every page and API, and enforce what each role may do.",
        "inputs": "e-mail, password (login form); current/new password; session cookie on every request",
        "outputs": "signed session cookie; redirect to dashboard or generic error; 403 for forbidden pages; audit events",
        "logic": [
            "load_logged_in_user() runs before every request: reads user_id from the signed session, loads the "
            "user from D1 and stores it in flask.g; inactive users are logged out.",
            "login(): normalises the e-mail, checks the lock-out (locked_until > now), verifies the password with "
            "check_password_hash (scrypt). On failure it increments failed_attempts and sets locked_until when "
            "the limit (5) is reached; the same message is shown for unknown e-mail and wrong password to "
            "prevent user enumeration.",
            "On success the session is cleared and recreated (prevents session fixation), the failure counter "
            "is reset, and the user is redirected - only to local paths (prevents open redirect).",
            "@login_required and @role_required('admin') decorators wrap views; denied access is audited.",
            "change_password() re-checks the current password and enforces the password policy "
            "(8+ characters, upper, lower, digit).",
        ],
        "data": "D1 users (read/update), D8 audit_logs (insert); Flask session dict {user_id}",
    },
    {
        "id": "M2", "name": "Patient Registration & Audio Upload", "process": "P2",
        "files": "consultations.py, storage.py, static/js/app.js",
        "purpose": "Capture a consultation by upload, browser recording or typed text, validate it, register the "
                   "patient, store the input encrypted and start processing.",
        "inputs": "optional patient name, age, gender; audio file or recorded blob or consultation text",
        "outputs": "PATIENT and AUDIO_FILE rows; encrypted file; queued job; JSON {audio_id, url} or error",
        "logic": [
            "Client side (app.js): checks extension, size and duration (reads audio metadata in the browser), "
            "records with MediaRecorder, and uploads with XMLHttpRequest to show a progress bar.",
            "Server side: validates demographics (age 0-130, gender from list, name <= 100 chars), sanitises the "
            "file name (secure_filename), checks extension and size, decodes the file with PyAV to confirm it is "
            "real audio and that it is within 60 minutes; typed text must be 20-20 000 characters.",
            "Creates a unique patient_id (PT + 3 letters + 2 digits, regenerated on collision).",
            "SecureStorage.save() writes the bytes encrypted with Fernet under a random UUID file name in a "
            "per-patient folder; the user-supplied name is never used as a path.",
            "Inserts the AUDIO_FILE row (status PENDING), audits CONSULTATION_UPLOADED and calls "
            "pipeline.start_job().",
            "status() returns the stage states for the live tracker; retry() deletes partial results and restarts.",
        ],
        "data": "D2 patients, D3 audio_files (insert), D8; files under instance/storage/<patient_id>/",
    },
    {
        "id": "M3", "name": "Transcription", "process": "P3", "files": "services/speech.py",
        "purpose": "Convert the spoken consultation into text in the spoken language (Hindi).",
        "inputs": "decrypted temporary audio file; language code 'hi'",
        "outputs": "transcript text, audio duration; TRANSCRIPTS row; status TRANSCRIBED",
        "logic": [
            "get_transcriber(config) returns WhisperTranscriber (default), AwsTranscriber or MockTranscriber.",
            "The Whisper model is loaded once per process (thread-safe singleton) with 8-bit quantisation; a "
            "module-wide lock allows one decode at a time so that two jobs do not compete for the CPU/GPU.",
            "transcribe() calls Whisper with task='transcribe', beam size 5, voice-activity detection (skips "
            "silence) and condition_on_previous_text=False (prevents repetition loops on noisy audio).",
            "AwsTranscriber uploads to S3, starts a Transcribe job and polls with exponential back-off.",
        ],
        "data": "D3 (read stored_path, update status), D4 transcripts (insert)",
    },
    {
        "id": "M4", "name": "Translation", "process": "P4", "files": "services/speech.py",
        "purpose": "Produce an English version of the consultation.",
        "inputs": "transcript text and the same temporary audio file",
        "outputs": "English text; TRANSLATIONS row; status TRANSLATED",
        "logic": [
            "WhisperTranslator runs Whisper with task='translate', which translates directly from the audio, "
            "avoiding the error accumulation of transcribe-then-translate.",
            "For English input (typed text or SOURCE_LANGUAGE=en) PassThroughTranslator returns the text unchanged.",
            "AwsTranslator splits long text at Hindi sentence ends (danda) into chunks below the 10 000-byte API "
            "limit and joins the translated chunks.",
        ],
        "data": "D4 (read), D5 translations (insert)",
    },
    {
        "id": "M5", "name": "Medical Entity Extraction", "process": "P5",
        "files": "services/medical_nlp.py, services/lexicon.py",
        "purpose": "Find clinical entities in the English text, code them, and detect and mask PHI.",
        "inputs": "English consultation text",
        "outputs": "list of entities with category/code/attributes; masked text; demographics; ANALYSES and "
                   "MEDICAL_ENTITIES rows; status ANALYZED",
        "logic": [
            "Regular expressions are compiled once from the lexicon, longest term first, whole words only.",
            "For each sentence all candidate matches of all categories are collected and the longest "
            "non-overlapping ones accepted, e.g. 'blood sugar' (test) wins over 'sugar' (diabetes).",
            "NegEx-style negation: a cue such as 'no', 'denies', 'without' within the five preceding words marks "
            "the finding negated; 'but/however' ends the scope.",
            "ConText-style hypothetical detection: findings after 'if', 'in case', 'whenever' are warning "
            "signs, not complaints; they are reported in the notes.",
            "Medication clauses (up to the next medicine in the sentence) are parsed for strength (650 mg), frequency (twice a day -> 1-0-1, at night -> "
            "0-0-1, SOS), duration (for 2 weeks -> 14 days), meal timing and route.",
            "PHI detection finds names after cues (my name is, Mr., Mrs.), ages, phone numbers, e-mails and "
            "dates, replaces them with [NAME], [AGE] ..., and infers gender from pronouns/relations.",
            "All rows are inserted in one transaction; detected demographics fill only empty patient fields.",
        ],
        "data": "D5 (read), D6 analyses + medical_entities (insert), D2 (update); "
                "lexicon dictionaries SYMPTOMS, CONDITIONS, MEDICATIONS, sets TESTS, PROCEDURES, ANATOMY",
    },
    {
        "id": "M6", "name": "Report Generation", "process": "P6",
        "files": "services/report_generator.py, pipeline.py",
        "purpose": "Assemble and validate the structured report and complete the consultation.",
        "inputs": "English text, analysis result, patient information",
        "outputs": "report JSON (ten sections); REPORTS row; status COMPLETED; audit REPORT_GENERATED",
        "logic": [
            "TemplateReportGenerator builds each section from non-negated entities: complaints with duration, "
            "diagnosis (conditions as primary/secondary, otherwise symptoms as provisional), medication table "
            "with M-A-N schedule, history, vitals (BP, temperature, pulse, sugar, SpO2), care advice and red "
            "flags looked up by ICD-10 prefix, and notes listing denied findings.",
            "ClaudeReportGenerator / BedrockReportGenerator send the consultation, the coded entities and the "
            "target JSON skeleton to Claude and parse the JSON reply.",
            "validate_report() checks that all ten sections exist with the right types; if an AI generator "
            "raises any error the pipeline uses the template generator and records 'template-engine (fallback)'.",
            "run_pipeline() saves each stage result as soon as it is produced and records the time of every "
            "stage for the tracker; any exception sets status ERROR with the failing stage and message.",
        ],
        "data": "D6 (read), D7 reports (insert), D3 (status), D8",
    },
    {
        "id": "M7", "name": "Report Management & Delivery", "process": "P7",
        "files": "reports.py, services/pdf_export.py, templates/_report_body.html",
        "purpose": "Let doctors find, read, sign off, print, download and delete reports.",
        "inputs": "search query, status, date range; audio_id for actions",
        "outputs": "history list; PDF, JSON, HTML files; print view; JSON API responses",
        "logic": [
            "history() validates the filters (status from a fixed list, dates in YYYY-MM-DD) and calls "
            "search_consultations(), which builds a parameterised query on the view v_consultations; doctors "
            "are restricted to their own rows.",
            "Every action first calls get_owned_consultation() (404 if missing, 403 and audit if not owned).",
            "render_pdf() lays out the report on A4 with tables that grow to fit wrapped text and a page "
            "footer with report number and page x/y.",
            "review() sets is_reviewed and reviewed_by; delete() removes the encrypted file and the "
            "AUDIO_FILES row, and the database cascades the delete to D4-D7.",
            "/api/reports and /api/reports/<id> return JSON for integration with other systems.",
        ],
        "data": "v_consultations view, D3-D7 (read), D7 (update), D3 (delete), D8",
    },
    {
        "id": "M8", "name": "Administration & Audit", "process": "P8", "files": "admin.py",
        "purpose": "User and role management, audit review and configuration overview for administrators.",
        "inputs": "new user details; activate/deactivate; new password; audit action filter",
        "outputs": "USERS rows; audit trail page; settings page",
        "logic": [
            "All views are protected by @role_required('admin').",
            "users(): validates name, e-mail (pattern, uniqueness), role and password policy before inserting.",
            "toggle_user() prevents an admin from deactivating their own account; reset_password() also clears "
            "a lock-out.",
            "audit_log() shows the latest 300 entries, optionally filtered by an action from a fixed list.",
        ],
        "data": "D1 (insert/update), D8 (read)",
    },
]


def chapter_modules(r):
    r.chapter_heading("Module Description")
    r.para(
        "The system is divided into eight functional modules. Module Mi implements DFD process Pi, "
        "so the module structure follows the Level 1 DFD exactly (Section 5.10). Two supporting "
        "components are shared by all modules: the data-access layer (db.py, all SQL statements) and "
        "the configuration (config.py). For each module the purpose, inputs, outputs, processing logic "
        "and data structures are given below; this also gives an estimate of the effort in each part.")
    for m in MODULE_DETAILS:
        r.h2(f"6.{MODULE_DETAILS.index(m) + 1} {m['id']} - {m['name']} (DFD {m['process']})")
        r.table(["Aspect", "Description"], [
            ["Purpose", m["purpose"]], ["Source files", m["files"]],
            ["Inputs", m["inputs"]], ["Outputs", m["outputs"]], ["Data stores / structures", m["data"]],
        ], widths=[3.6, 12.2], size=9.5)
        r.para("**Process logic**")
        r.bullets(m["logic"], numbered=False)

    r.h2("6.9 Supporting Data Structures")
    r.table(["Structure", "Type", "Where", "Purpose"], [
        ["JOBS", "dict audio_id -> {state, message, stages{}, timings{}}", "pipeline.py",
         "in-memory progress for the live tracker, protected by a lock"],
        ["_executor", "ThreadPoolExecutor(max_workers=2)", "pipeline.py", "bounded background workers (queue)"],
        ["_model_cache", "dict (model, device, type) -> WhisperModel", "speech.py", "load each model once"],
        ["SYMPTOMS / CONDITIONS", "dict term -> (ICD-10-CM code, description)", "lexicon.py", "diagnosis coding"],
        ["MEDICATIONS", "dict term -> (RxCUI, generic name, class)", "lexicon.py", "medication coding incl. brands"],
        ["TESTS / PROCEDURES / ANATOMY", "set of terms", "lexicon.py", "entity recognition"],
        ["CARE_ADVICE / RED_FLAGS", "dict ICD-10 prefix -> advice", "lexicon.py", "report care / follow-up"],
        ["entity", "dict {category, text, code_system, code, description, attribute, confidence, negated, dosage}",
         "medical_nlp.py", "uniform result of every NLP provider"],
        ["report", "dict with ten sections (Section 5.3.3)", "report_generator.py", "the medical report document"],
        ["sqlite3.Row", "row object (dict-like)", "db.py", "query results accessed by column name"],
    ], caption="Main data structures", widths=[3.3, 5.0, 2.8, 4.7], size=9)
