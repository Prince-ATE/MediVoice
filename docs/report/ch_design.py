"""Chapter 5 Software Design."""
from .facts import FIGURES
from .schema_spec import TABLES

FLOWS = [
    # id, name, from, to, composition
    ("F1", "login credentials", "DOCTOR / ADMINISTRATOR", "P1", "email + password"),
    ("F2", "session / access decision", "P1", "DOCTOR", "session cookie | error message | 403"),
    ("F3", "user record", "D1", "P1", "user_id + password_hash + role + is_active + failed_attempts + locked_until"),
    ("F4", "failed attempts, last login", "P1", "D1", "failed_attempts + locked_until | last_login"),
    ("F5", "login events", "P1", "D8", "user_id + action (LOGIN_*) + ip_address"),
    ("F6", "patient details, consultation audio / text", "DOCTOR", "P2",
     "[patient_name] + [age] + [gender] + (audio_file | consultation_text)"),
    ("F7", "spoken consultation (recorded)", "PATIENT", "P2", "speech captured as audio_file"),
    ("F8", "patient record", "P2", "D2", "patient_id + full_name + age + gender + created_by"),
    ("F9", "audio metadata", "P2", "D3", "patient_id + user_id + original_filename + stored_path + file_format + size + duration"),
    ("F10", "upload event", "P2", "D8", "CONSULTATION_UPLOADED + audio_id + details"),
    ("F11", "audio file", "D3", "P3, P4", "encrypted audio (stored_path) -> decrypted temporary file"),
    ("F12", "Hindi transcript", "P3", "D4", "audio_id + transcript_text + language_code + engine"),
    ("F13", "transcript", "D4", "P4", "transcript_id + transcript_text"),
    ("F14", "English translation", "P4", "D5", "transcript_id + translated_text + engine"),
    ("F15", "English text", "D5", "P5", "translated_text"),
    ("F16", "coded entities, de-identified text", "P5", "D6",
     "analysis header + masked_text + {category + text + code_system + code + description + attribute + is_negated + confidence}"),
    ("F17", "demographics", "P5", "D2", "full_name + age + gender (only empty fields)"),
    ("F18", "entities / patient details", "D6, D2", "P6", "entities + masked_text / patient_id + name + age + gender"),
    ("F19", "report JSON", "P6", "D7", "report_json + generator + processing_seconds"),
    ("F20", "report-generated event", "P6", "D8", "REPORT_GENERATED + audio_id + generator"),
    ("F21", "consultation status / report", "D3, D7", "P7", "status + error_message / report_json + is_reviewed"),
    ("F22", "search criteria, review sign-off", "DOCTOR", "P7", "query + status + date_from + date_to | audio_id"),
    ("F23", "status, history, report PDF / JSON / HTML", "P7", "DOCTOR", "status + {consultation} | report file"),
    ("F24", "printed report", "P7", "PATIENT", "signed A4 report"),
    ("F25", "view / download events", "P7", "D8", "REPORT_VIEWED | REPORT_DOWNLOADED | REPORT_REVIEWED ..."),
    ("F26", "user details, password reset", "ADMINISTRATOR", "P8", "full_name + email + role + password"),
    ("F27", "user accounts", "P8", "D1", "new / updated user rows"),
    ("F28", "audit entries", "D8", "P8", "{logged_at + user_id + action + entity + ip_address + details}"),
    ("F29", "user list, audit report", "P8", "ADMINISTRATOR", "{user} | {audit entry}"),
]

MODULES = [
    ("M1", "Authentication & Authorisation", "P1", "auth.py", "D1, D8"),
    ("M2", "Patient Registration & Audio Upload", "P2", "consultations.py, storage.py", "D2, D3, D8"),
    ("M3", "Transcription", "P3", "services/speech.py (Transcriber)", "D3, D4"),
    ("M4", "Translation", "P4", "services/speech.py (Translator)", "D4, D5"),
    ("M5", "Medical Entity Extraction", "P5", "services/medical_nlp.py, lexicon.py", "D5, D6, D2"),
    ("M6", "Report Generation", "P6", "services/report_generator.py, pipeline.py", "D6, D7, D8"),
    ("M7", "Report Management & Delivery", "P7", "reports.py, services/pdf_export.py", "D3-D7, D8"),
    ("M8", "Administration & Audit", "P8", "admin.py", "D1, D8"),
]


def chapter_design(r):
    r.chapter_heading("Software Design")
    r.para(
        "This chapter presents the logical and physical design. To satisfy the evaluator's comments, "
        "one naming scheme is used in every model: processes P1-P8 (DFD) are implemented by modules "
        "M1-M8, and data stores D1-D8 (DFD) are the entities of the ERD and the tables of the "
        "database. Section 5.6 maps them explicitly.")

    # ------------------------------------------------------------ architecture
    r.h2("5.1 System Architecture")
    r.figure(FIGURES / "fig_architecture.png", "Layered architecture of MediVoice")
    r.para(
        "MediVoice uses a four-layer client-server architecture:")
    r.bullets([
        ("Presentation layer", "HTML5 pages rendered by Jinja2 templates, styled with Bootstrap 5; a "
         "single JavaScript file handles validation, recording (MediaRecorder API), upload progress and "
         "status polling. All assets are served locally, so the UI works offline."),
        ("Application layer", "a Flask application created by an application factory. Each functional "
         "area is a blueprint (M1, M2, M7, M8). A security layer applies CSRF tokens, RBAC decorators "
         "and HTTP security headers to every request."),
        ("Processing layer", "a pipeline orchestrator executes the AI stages M3-M6 in a background "
         "worker pool, so the web server stays responsive. Each stage obtains its engine from a "
         "factory function that reads the provider setting (strategy pattern)."),
        ("Data layer", "SQLite database (tables D1-D8), the encrypted file store for audio, and the "
         "Whisper model cache on disk."),
    ])
    r.para(
        "**Design patterns used:** application factory, blueprint (modularisation), strategy/provider "
        "(interchangeable AI engines), template method (common Whisper base class), singleton (one "
        "loaded speech model per process), repository / data-access layer (all SQL in db.py), and "
        "fallback (template report if the AI generator fails).")

    # --------------------------------------------------------------------- DFD
    r.h2("5.2 Data Flow Diagrams")
    r.para(
        "The DFDs use Yourdon/DeMarco notation: circles are processes, rectangles are external "
        "entities, open-ended rectangles are data stores and arrows are labelled data flows. Every "
        "process has at least one input and one output, and the flows of a child diagram balance with "
        "the flows of its parent process.")
    r.table(["Symbol", "Meaning", "Naming in MediVoice"], [
        ["Rectangle", "External entity (source / sink)", "DOCTOR, ADMINISTRATOR, PATIENT"],
        ["Circle", "Process transforming data", "P1 ... P8 (Level 1); 3.1 ... 6.3 (Level 2)"],
        ["Open rectangle", "Data store", "D1 USERS ... D8 AUDIT_LOGS (= database tables)"],
        ["Arrow", "Data flow (labelled)", "F1 ... F29 (see data dictionary)"],
        ["Store with extra stroke / entity with corner mark", "Duplicate symbol drawn again to avoid crossing lines", "e.g. D3, D8, DOCTOR"],
    ], caption="DFD notation", widths=[3, 5.5, 7.3])
    r.h3("5.2.1 Level 0 DFD (context diagram)")
    r.figure(FIGURES / "fig_dfd0.png", "Context diagram (Level 0 DFD)", 14)
    r.para(
        "At the highest level the whole system is a single process. The doctor supplies login "
        "credentials, the consultation (audio or text) and patient details, and receives status "
        "updates and the medical report. The administrator manages user accounts and receives the "
        "audit report. The patient takes part only indirectly: the spoken consultation is recorded "
        "by the doctor and the patient receives the printed report.")
    r.h3("5.2.2 Level 1 DFD")
    r.figure(FIGURES / "fig_dfd1.png", "Level 1 DFD")
    r.para(
        "Level 1 decomposes the system into the eight processes, one per module, and shows the eight "
        "data stores. P1 authenticates users against D1. P2 creates the patient (D2) and the "
        "consultation (D3). P3 to P6 form the processing chain, each reading the output of the "
        "previous stage and writing its own data store (D4, D5, D6, D7) and the status in D3. P7 "
        "reads the chain for search, viewing and download; P8 maintains D1 and reads D8. Every "
        "process writes audit events to D8.")
    r.h3("5.2.3 Level 2 DFD - AI processing (P3 to P6)")
    r.figure(FIGURES / "fig_dfd2_processing.png", "Level 2 DFD of the AI processing chain (P3-P6)")
    r.para(
        "The processing chain is decomposed further. 3.1 decrypts the stored audio into a temporary "
        "file; 3.2 runs Whisper ASR to obtain the Hindi transcript (D4). 4.1 runs Whisper in "
        "translation mode to obtain English text (D5). 5.1 splits the text into sentences, 5.2 "
        "matches terms against the knowledge base K1 (ICD-10-CM / RxNorm lexicon) using longest match, "
        "5.3 applies negation detection and dosage parsing, and 5.4 detects and masks PHI; the "
        "results go to D6 and detected demographics update D2. 6.1 assembles the report sections, 6.2 "
        "validates them (falling back to the template generator if needed) and 6.3 stores the report "
        "(D7) and the final status (D3).")
    r.h3("5.2.4 Level 2 DFD - authentication (P1)")
    r.figure(FIGURES / "fig_dfd2_auth.png", "Level 2 DFD of authentication and authorisation (P1)")
    r.para(
        "1.1 validates the input, 1.2 checks whether the account is locked, 1.3 verifies the password "
        "against the scrypt hash in D1, 1.4 creates a new session on success, and 1.5 records the "
        "failure and locks the account after five failures. 1.6 authorises every later request by "
        "role. All outcomes are written to D8.")

    # ------------------------------------------------------- data dictionary
    r.h2("5.3 Data Dictionary")
    r.para(
        "The data dictionary defines every data store, data flow and composite data element of the "
        "DFDs. Notation: + means *and*, | means *or*, { } means *repetition*, [ ] means *optional*.")
    r.h3("5.3.1 Data stores")
    r.table(["ID", "Data store (= table)", "ERD entity", "Contents", "Written by"],
            [[s, t, e, d, m] for s, t, e, m, d, _ in TABLES],
            caption="Data stores", widths=[1.0, 3.3, 3.0, 5.8, 2.7], size=9)
    r.para("In addition, the Level 2 DFD shows **K1 LEXICON**, the read-only ICD-10-CM / RxNorm knowledge "
           "base (services/lexicon.py). It is reference data maintained with the code, not a database "
           "table, and is therefore an external interface file in the function-point count.")
    r.h3("5.3.2 Data flows")
    r.table(["ID", "Data flow", "From", "To", "Composition"], [list(f) for f in FLOWS],
            caption="Data flows", widths=[1.0, 3.0, 2.8, 2.4, 6.6], size=8.5)
    r.h3("5.3.3 Composite data elements")
    r.table(["Element", "Definition"], [
        ["patient_id", "'PT-' + 3{upper-case letter}3 + 2{digit}2"],
        ["consultation_status", "PENDING | TRANSCRIBED | TRANSLATED | ANALYZED | COMPLETED | ERROR"],
        ["entity_category", "CONDITION | SYMPTOM | MEDICATION | TEST | PROCEDURE | ANATOMY | TIME_EXPRESSION | PHI"],
        ["schedule", "morning + '-' + afternoon + '-' + night (each 0 | 1), e.g. 1-0-1 | 'SOS'"],
        ["dosage", "[strength] + [schedule] + [duration_days] + [meal_timing] + [route]"],
        ["report_json", "patient_information + {allergy} + {complaint} + medical_history + clinical_findings "
         "+ {diagnosis} + {medication} + {care} + {follow_up} + {note}"],
        ["diagnosis", "type + condition + icd10_code"],
        ["medication", "name + rxnorm_code + schedule + route + duration_days + meal_timing + purpose"],
        ["role", "admin | doctor"],
    ], caption="Composite data elements", widths=[3.5, 12.3], size=9.5)

    # ---------------------------------------------------------------- ERD
    r.h2("5.4 Entity-Relationship Diagram")
    r.figure(FIGURES / "fig_erd.png", "ER diagram (Chen notation) with cardinality")
    r.para(
        "Rectangles are entities, diamonds relationships and ellipses attributes (primary keys "
        "underlined). The full attribute list of every entity is given in the table structures of "
        "Section 5.7. Cardinalities are:")
    r.table(["Relationship", "Entities", "Cardinality", "Participation", "Implemented by"], [
        ["registers", "USER - PATIENT", "1 : N", "PATIENT total", "patients.created_by FK"],
        ["uploads", "USER - AUDIO_FILE", "1 : N", "AUDIO_FILE total", "audio_files.user_id FK"],
        ["has", "PATIENT - AUDIO_FILE", "1 : N", "AUDIO_FILE total", "audio_files.patient_id FK"],
        ["produces", "AUDIO_FILE - TRANSCRIPT", "1 : 1", "TRANSCRIPT total", "transcripts.audio_id FK UNIQUE"],
        ["translated into", "TRANSCRIPT - TRANSLATION", "1 : 1", "TRANSLATION total", "translations.transcript_id FK UNIQUE"],
        ["analysed into", "TRANSLATION - ANALYSIS", "1 : 1", "ANALYSIS total", "analyses.translation_id FK UNIQUE"],
        ["contains", "ANALYSIS - MEDICAL_ENTITY", "1 : N", "MEDICAL_ENTITY total", "medical_entities.analysis_id FK"],
        ["generates", "ANALYSIS - REPORT", "1 : 1", "REPORT total", "reports.analysis_id FK UNIQUE"],
        ["reviews", "USER - REPORT", "1 : N", "both partial", "reports.reviewed_by FK (nullable)"],
        ["performs", "USER - AUDIT_LOG", "1 : N", "both partial", "audit_logs.user_id FK (nullable)"],
    ], caption="Relationships and cardinalities", widths=[2.4, 4.2, 1.8, 3.0, 4.4], size=9)
    r.para(
        "MEDICAL_ENTITY depends on ANALYSIS for its existence (it is deleted with it); it is "
        "nevertheless given its own surrogate key entity_id so that it can be referenced and indexed.")

    # ------------------------------------------------------------ mapping
    r.h2("5.5 Relational Schema (Referential Diagram)")
    r.figure(FIGURES / "fig_schema.png", "Relational schema with primary and foreign keys")

    r.h2("5.6 Mapping of ERD Entities, DFD Data Stores, Tables and Modules")
    r.para(
        "The following table is the synchronisation requested by the evaluator. Each row shows that "
        "one ERD entity is one DFD data store and one physical table, which DFD processes use it and "
        "which module implements those processes.")
    rows = []
    users = {"D1": "P1 (read), P8 (write)", "D2": "P2 (write), P5 (update)", "D3": "P2 (write), P3-P6 (status), P7 (read)",
             "D4": "P3 (write), P4 (read)", "D5": "P4 (write), P5 (read)", "D6": "P5 (write), P6/P7 (read)",
             "D7": "P6 (write), P7 (read/update)", "D8": "all (write), P8 (read)"}
    for store, table, entity, module, _, cols in TABLES:
        pk = next(c[0] for c in cols if c[2].startswith("PK"))
        rows.append([entity, f"{store}", table, pk, users[store], module])
    r.table(["ERD entity", "DFD store", "Table", "Primary key", "DFD processes", "Module"], rows,
            caption="ERD - DFD - table - module mapping", widths=[3.0, 1.4, 3.0, 2.6, 3.6, 2.2], size=9)

    # ------------------------------------------------------- table structures
    r.h2("5.7 Database Design - Table Structures")
    r.para(
        "PK = primary key, FK = foreign key, AK = alternate (candidate) key enforced by UNIQUE. Every "
        "table has a surrogate or natural primary key, NOT NULL on mandatory attributes, CHECK "
        "constraints for value ranges and enumerations, and FOREIGN KEY constraints with explicit "
        "delete rules. SQLite enforces these when `PRAGMA foreign_keys = ON`, which db.connect() sets "
        "on every connection.")
    for store, table, entity, module, desc, cols in TABLES:
        r.h3(f"Table {table} ({store}, entity {entity})")
        r.para(desc)
        r.table(["Column", "Data type", "Key", "Constraint", "Description"], [list(c) for c in cols],
                caption=f"Structure of table {table}", widths=[3.2, 2.6, 1.3, 4.9, 3.8], size=8.5)

    # -------------------------------------------------------- normalisation
    r.h2("5.8 Normalisation")
    r.para(
        "The tables were derived by normalising the information that appears on one generated "
        "consultation report. Started from the un-normalised relation:")
    r.code("CONSULTATION_REPORT(patient_id, patient_name, age, gender, doctor_email, doctor_name, role,\n"
           "    audio_file, upload_time, status, hindi_text, english_text,\n"
           "    { entity_text, category, code, code_description, confidence },     <- repeating group\n"
           "    report_json, generator, reviewed_by_name)")
    r.bullets([
        ("First normal form (1NF)", "the repeating group of entities is removed into its own relation "
         "MEDICAL_ENTITY(audio_file, entity_no, entity_text, category, code, ...), so every attribute "
         "holds a single atomic value. Lists inside the report document (complaints, medicines) are "
         "stored as one validated JSON value, which is atomic from the database's point of view; "
         "the queryable facts (codes) are kept in MEDICAL_ENTITY."),
        ("Second normal form (2NF)", "in MEDICAL_ENTITY with key (audio_file, entity_no) and in the "
         "remaining relation with key audio_file, no attribute may depend on part of a composite key. "
         "A surrogate key entity_id is introduced and the dependency of all processing results on the "
         "consultation is split into the 1:1 chain TRANSCRIPT, TRANSLATION, ANALYSIS, REPORT, each "
         "depending on the whole key of its parent."),
        ("Third normal form (3NF)", "transitive dependencies are removed: patient_name, age, gender "
         "depend on patient_id, not on the consultation, so they move to PATIENTS; doctor_name and role "
         "depend on the user, so they move to USERS (consultations keep only the FK user_id); "
         "reviewed_by_name is replaced by the FK reviewed_by. Report rows no longer repeat patient or "
         "doctor data - they are reached through the FK chain."),
    ])
    r.para(
        "All eight tables are therefore in 3NF (in fact BCNF: every determinant is a candidate key). "
        "The view `v_consultations` joins the chain back together for the history list, so the "
        "application gets a convenient de-normalised read model without storing redundant data.")
    r.para(
        "**Controlled de-normalisation:** analyses.phi_count could be computed from "
        "medical_entities, but is stored to avoid a count query on every page view; it is written once "
        "in the same transaction as the entities and never updated, so it cannot become inconsistent.")

    r.h2("5.9 Data Integrity and Constraints")
    r.table(["Integrity type", "Implementation"], [
        ["Entity integrity", "Every table has a PRIMARY KEY (INTEGER AUTOINCREMENT or the patterned patient_id); "
         "primary keys are never NULL"],
        ["Alternate keys", "users.email UNIQUE (case-insensitive); audio_files.stored_path UNIQUE; the "
         "1:1 FKs transcripts.audio_id, translations.transcript_id, analyses.translation_id, "
         "reports.analysis_id are UNIQUE"],
        ["Referential integrity", "FOREIGN KEYs with ON DELETE CASCADE along the processing chain "
         "(deleting a consultation removes its transcript, translation, analysis, entities and report), "
         "RESTRICT for users referenced as creator/uploader, SET NULL for reviewer and audit user"],
        ["Domain constraints", "CHECK on role, status, category, code_system, gender, age 0-130, "
         "confidence 0-1, sizes > 0, flags in (0,1), patient_id pattern, e-mail pattern, json_valid(report_json)"],
        ["Business rules (triggers)", "trg_audit_no_update / trg_audit_no_delete make AUDIT_LOGS append-only"],
        ["Transactions", "an analysis and all its entities are inserted in one transaction; retry "
         "deletes partial results in one transaction"],
        ["Application validation", "server-side checks on every input (Section 8.6) before SQL is executed"],
    ], caption="Data integrity and constraints", widths=[3.8, 12.0], size=9.5)
    r.h3("Indexes and storage estimation")
    r.table(["Index", "Columns", "Used by"], [
        ["idx_audio_patient", "audio_files(patient_id)", "patient history, search"],
        ["idx_audio_user", "audio_files(user_id, uploaded_at)", "doctor dashboard (own, newest first)"],
        ["idx_audio_status", "audio_files(status)", "status filter, start-up recovery"],
        ["idx_entity_analysis", "medical_entities(analysis_id, category)", "report page entity list"],
        ["idx_audit_time", "audit_logs(logged_at)", "audit trail"],
    ], caption="Indexes", widths=[4, 6, 5.8])
    r.para(
        "Measured on test data, one consultation uses roughly 2-6 KB of text in transcripts and "
        "translations, about 30 entity rows (~3 KB), a 4-6 KB report and ~0.5 KB of audit rows, i.e. "
        "about 15 KB of database space. A clinic with 40 consultations a day therefore adds about "
        "0.6 MB per day or 220 MB per year to the database. Audio dominates storage: a 5-minute AAC "
        "voice note is about 1-3 MB (about 40-120 GB over a year at the same rate), which is why "
        "deletion of old audio is listed in future scope.")

    # --------------------------------------------------------- modules map
    r.h2("5.10 Module Structure and Mapping to DFD Processes")
    r.figure(FIGURES / "fig_modules.png", "Module structure chart", 15.5)
    r.table(["Module", "Name", "DFD process", "Source file(s)", "Data stores"], [list(m) for m in MODULES],
            caption="Module - DFD process mapping", widths=[1.4, 4.4, 1.8, 5.2, 3.0], size=9)

    # ---------------------------------------------------------------- UML
    r.h2("5.11 Use-Case Diagram")
    r.figure(FIGURES / "fig_usecase.png", "Use-case diagram")
    r.para("The main use cases are described below.")
    r.table(["Item", "UC-01 Create consultation and obtain report"], [
        ["Actor", "Doctor (also Administrator)"],
        ["Pre-condition", "Doctor is logged in"],
        ["Main flow", "1. Doctor opens dashboard. 2. Optionally enters patient name, age, gender. 3. Uploads a "
         "file, records audio or types text. 4. System validates and stores the input encrypted and creates "
         "PATIENT and AUDIO_FILE records. 5. System runs transcription, translation, analysis and report "
         "generation, showing progress. 6. System shows the report with transcript and coded entities."],
        ["Alternative flows", "3a. Invalid type/size/duration: error shown, nothing stored. 5a. A stage fails: "
         "status ERROR with reason; doctor may retry. 5b. AI generator fails: template report is used."],
        ["Post-condition", "D2-D7 rows exist; status COMPLETED; audit events written"],
    ], caption="Use-case description UC-01", widths=[3.2, 12.6], size=9.5)
    r.table(["Item", "UC-02 Login"], [
        ["Actor", "Doctor, Administrator"],
        ["Main flow", "1. User enters e-mail and password. 2. System checks lock-out, verifies the hash, "
         "resets the failure counter, creates a new session and opens the dashboard."],
        ["Alternative flows", "2a. Wrong password: generic error, failure counted; after 5 failures the account "
         "is locked for 15 minutes. 2b. Inactive account: generic error."],
        ["Post-condition", "Session established; LOGIN_SUCCESS or LOGIN_FAILED audited"],
    ], caption="Use-case description UC-02", widths=[3.2, 12.6], size=9.5)
    r.table(["Item", "UC-03 Manage users"], [
        ["Actor", "Administrator"],
        ["Main flow", "1. Admin opens Users. 2. Enters name, e-mail, role and initial password. 3. System "
         "validates (unique e-mail, password policy) and creates the user. Admin may activate/deactivate "
         "or reset a password (which also unlocks the account)."],
        ["Post-condition", "D1 updated; USER_CREATED / USER_DEACTIVATED / PASSWORD_RESET audited"],
    ], caption="Use-case description UC-03", widths=[3.2, 12.6], size=9.5)

    r.h2("5.12 Class Diagram")
    r.figure(FIGURES / "fig_class.png", "Class diagram of the processing components")
    r.para(
        "The four AI stages are defined by small interfaces (Transcriber, Translator, MedicalNLP, "
        "ReportGenerator). Each has a local implementation and one or more cloud implementations; "
        "the pipeline depends only on the interfaces, and factory functions (get_transcriber() etc.) "
        "choose the implementation from the configuration. WhisperTranscriber and WhisperTranslator "
        "share the model loading and decoding logic of their base class _WhisperBase. Python's duck "
        "typing is used instead of abstract base classes, so a new provider only needs the same method "
        "signature.")

    r.h2("5.13 Sequence Diagram")
    r.figure(FIGURES / "fig_sequence.png", "Sequence diagram - creating a consultation")
    r.para(
        "The upload request returns as soon as the file is stored and the job is queued, so the "
        "browser never waits for the AI stages. The browser then polls the status endpoint every two "
        "seconds and reloads the page when the status becomes COMPLETED or ERROR.")

    r.h2("5.14 Activity Diagram")
    r.figure(FIGURES / "fig_activity.png", "Activity diagram - from login to report", 13.5)

    r.h2("5.15 State Diagram")
    r.figure(FIGURES / "fig_state.png", "State diagram of a consultation (audio_files.status)", 14.5)
    r.para(
        "The state is stored in audio_files.status and changes only in the pipeline. Any processing "
        "state can move to ERROR; ERROR returns to PENDING when the doctor retries. Consultations "
        "found in a non-final state when the server starts are moved to ERROR (\"interrupted by a "
        "server restart\"), because jobs are held in memory.")

    # -------------------------------------------------- procedural design
    r.h2("5.16 Procedural Design")
    r.figure(FIGURES / "fig_flowchart.png", "Flowchart of the processing pipeline (run_pipeline)", 12.5)
    r.h3("Pseudo-code of the medical entity extraction algorithm")
    r.code("""ALGORITHM AnalyseText(text)
  entities <- empty list
  FOR EACH sentence s IN SplitSentences(text) DO
      candidates <- all matches in s of the medication, test, condition, symptom,
                    procedure and anatomy patterns (whole words, case-insensitive)
      SORT candidates BY length DESC, category priority ASC, position ASC
      accepted <- candidates that do not overlap an already accepted match   // longest match
      FOR EACH match m IN accepted (in text order) DO
          negated <- NegationCueWithin(5 words before m, stopping at "but/however")
          IF m is CONDITION or SYMPTOM THEN
              (code, description) <- LEXICON_ICD10[m]
              duration <- first time expression within 40 characters after m
          ELSE IF m is MEDICATION THEN
              (rxcui, generic, class) <- LEXICON_RXNORM[m]
              dosage <- ParseStrength, Frequency(1-0-1), Duration, MealTiming, Route from s
          ADD entity(category, m, code, description, attributes, confidence, negated)
              unless an identical concept was already added
      ADD time expressions of s
  (phi, maskedText, demographics) <- DetectPHI(text)     // regex: name, age, phone, e-mail, date
  RETURN entities + phi, maskedText, demographics""")
    r.h3("Pseudo-code of the template report generator")
    r.code("""ALGORITHM GenerateReport(text, entities, patient)
  findings <- entities that are not negated
  complaints <- symptoms with their duration
  diagnosis  <- conditions (first = Primary, rest = Secondary);
                if no condition: up to three symptoms as Provisional
  medications <- each MEDICATION with parsed dosage, RxNorm code and drug class
  history     <- conditions mentioned with 'history of / known case of / has'
  vitals      <- BP, temperature, pulse, sugar, SpO2 found by regular expressions
  care, redFlags <- advice from knowledge base for every ICD-10 prefix found
  notes       <- denied findings, procedures, "to be reviewed by doctor"
  report <- assemble sections; VALIDATE all ten sections present and typed
  RETURN report""")

    # ------------------------------------------------------- UI design
    r.h2("5.17 User Interface Design")
    r.para(
        "The interface follows a small set of rules: one primary action per screen, the same "
        "navigation bar on every page (Dashboard, Reports, Administration for admins, user menu), "
        "consistent colours for status (green completed, amber in progress, red failed), icons with "
        "text labels, and messages that say what to do next. Forms validate in the browser for "
        "immediate feedback and again on the server. Names in the UI match the data model (Patient "
        "ID, status values, report sections), so the screens are coherent with the DFD flows: the "
        "dashboard form is flow F6, the status tracker shows F23, the report page and downloads "
        "are F23.")
    r.table(["Screen", "Purpose", "Main DFD flow"], [
        ["Login", "Authenticate (P1)", "F1, F2"],
        ["Dashboard", "Statistics, new consultation form (upload / record / type), recent list", "F6"],
        ["Consultation", "Live stage tracker; report, transcript, entities; downloads; review; delete", "F22, F23"],
        ["Reports", "History with search and filters", "F22, F23"],
        ["Users (admin)", "Create, activate/deactivate, reset password", "F26, F29"],
        ["Audit trail (admin)", "Filterable list of audit events", "F29"],
        ["System settings (admin)", "Active providers and limits", "-"],
        ["Print view", "A4 printable report with signature line", "F23, F24"],
    ], caption="Screens of the user interface", widths=[3.5, 9.0, 3.3])
