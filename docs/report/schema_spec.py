"""
Description of every table for the report (Section 5.7), verified against
the real database: ``verify()`` creates the schema in memory and asserts
that the documented columns are exactly the physical columns, so the report
can never drift out of sync with schema.sql.
"""
import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[2] / "medivoice" / "schema.sql"

# store id, table, entity, module(s) creating rows, description, columns
# column = (name, type, key, constraint, description)
TABLES = [
    ("D1", "users", "USER", "M1, M8", "Registered system users (doctors and administrators).", [
        ("user_id", "INTEGER", "PK", "AUTOINCREMENT", "Unique user identifier"),
        ("full_name", "VARCHAR(100)", "", "NOT NULL, length >= 2", "User's full name"),
        ("email", "VARCHAR(120)", "AK", "NOT NULL, UNIQUE, NOCASE, pattern _@_._", "Login e-mail (alternate key)"),
        ("password_hash", "VARCHAR(255)", "", "NOT NULL", "scrypt salted password hash"),
        ("role", "VARCHAR(10)", "", "NOT NULL, IN ('admin','doctor'), default 'doctor'", "Access role"),
        ("is_active", "INTEGER", "", "NOT NULL, IN (0,1), default 1", "Account enabled flag"),
        ("failed_attempts", "INTEGER", "", "NOT NULL, >= 0, default 0", "Consecutive failed logins"),
        ("locked_until", "TIMESTAMP", "", "NULL", "Lock-out expiry time"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Creation time"),
        ("last_login", "TIMESTAMP", "", "NULL", "Last successful login"),
    ]),
    ("D2", "patients", "PATIENT", "M2", "Patients whose consultations are recorded.", [
        ("patient_id", "VARCHAR(8)", "PK", "GLOB 'PT-[A-Z][A-Z][A-Z][0-9][0-9]'", "Patient identifier, e.g. PT-KZJ35"),
        ("full_name", "VARCHAR(100)", "", "NULL", "Patient name (entered or detected)"),
        ("age", "INTEGER", "", "NULL or 0-130", "Age in years"),
        ("gender", "VARCHAR(10)", "", "NULL or IN ('Male','Female','Other')", "Gender"),
        ("created_by", "INTEGER", "FK", "NOT NULL -> users.user_id, ON DELETE RESTRICT", "Registering user"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Registration time"),
    ]),
    ("D3", "audio_files", "AUDIO_FILE", "M2 (status: M3-M6)", "One consultation: the uploaded/recorded audio or typed text.", [
        ("audio_id", "INTEGER", "PK", "AUTOINCREMENT", "Consultation identifier"),
        ("patient_id", "VARCHAR(8)", "FK", "NOT NULL -> patients, ON DELETE CASCADE", "Patient"),
        ("user_id", "INTEGER", "FK", "NOT NULL -> users, ON DELETE RESTRICT", "Uploading doctor"),
        ("original_filename", "VARCHAR(255)", "", "NOT NULL (sanitised)", "File name as uploaded"),
        ("stored_path", "VARCHAR(255)", "AK", "NOT NULL, UNIQUE", "Server-generated encrypted file path"),
        ("file_format", "VARCHAR(8)", "", "NOT NULL", "mp3, wav, m4a, aac, ogg, webm, flac, txt"),
        ("file_size_bytes", "INTEGER", "", "NOT NULL, > 0", "Size before encryption"),
        ("duration_seconds", "REAL", "", "NULL or >= 0", "Audio duration"),
        ("is_encrypted", "INTEGER", "", "NOT NULL, IN (0,1)", "Encrypted at rest flag"),
        ("status", "VARCHAR(12)", "", "IN (PENDING, TRANSCRIBED, TRANSLATED, ANALYZED, COMPLETED, ERROR)", "Processing state"),
        ("error_message", "TEXT", "", "NULL", "Failure reason"),
        ("uploaded_at", "TIMESTAMP", "", "NOT NULL, default now", "Upload time"),
        ("completed_at", "TIMESTAMP", "", "NULL", "Completion / failure time"),
    ]),
    ("D4", "transcripts", "TRANSCRIPT", "M3", "Source-language transcript of a consultation.", [
        ("transcript_id", "INTEGER", "PK", "AUTOINCREMENT", "Transcript identifier"),
        ("audio_id", "INTEGER", "FK, AK", "NOT NULL, UNIQUE -> audio_files, CASCADE", "Consultation (1:1)"),
        ("language_code", "VARCHAR(5)", "", "NOT NULL, default 'hi'", "Spoken language"),
        ("transcript_text", "TEXT", "", "NOT NULL", "Recognised text"),
        ("engine", "VARCHAR(30)", "", "NOT NULL", "ASR engine, e.g. whisper-medium"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Creation time"),
    ]),
    ("D5", "translations", "TRANSLATION", "M4", "English translation of a transcript.", [
        ("translation_id", "INTEGER", "PK", "AUTOINCREMENT", "Translation identifier"),
        ("transcript_id", "INTEGER", "FK, AK", "NOT NULL, UNIQUE -> transcripts, CASCADE", "Transcript (1:1)"),
        ("source_language", "VARCHAR(5)", "", "NOT NULL", "Source language"),
        ("target_language", "VARCHAR(5)", "", "NOT NULL, default 'en'", "Target language"),
        ("translated_text", "TEXT", "", "NOT NULL", "English text"),
        ("engine", "VARCHAR(30)", "", "NOT NULL", "Translation engine"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Creation time"),
    ]),
    ("D6", "analyses", "ANALYSIS", "M5", "Header of the medical NLP analysis of a translation.", [
        ("analysis_id", "INTEGER", "PK", "AUTOINCREMENT", "Analysis identifier"),
        ("translation_id", "INTEGER", "FK, AK", "NOT NULL, UNIQUE -> translations, CASCADE", "Translation (1:1)"),
        ("engine", "VARCHAR(30)", "", "NOT NULL", "NLP engine"),
        ("phi_count", "INTEGER", "", "NOT NULL, >= 0", "Number of PHI items found"),
        ("masked_text", "TEXT", "", "NOT NULL", "De-identified text"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Creation time"),
    ]),
    ("D6", "medical_entities", "MEDICAL_ENTITY", "M5", "Individual entities found by an analysis (1:N).", [
        ("entity_id", "INTEGER", "PK", "AUTOINCREMENT", "Entity identifier"),
        ("analysis_id", "INTEGER", "FK", "NOT NULL -> analyses, CASCADE", "Owning analysis"),
        ("category", "VARCHAR(20)", "", "IN (CONDITION, SYMPTOM, MEDICATION, TEST, PROCEDURE, ANATOMY, TIME_EXPRESSION, PHI)", "Entity type"),
        ("entity_text", "VARCHAR(200)", "", "NOT NULL", "Text as found"),
        ("code_system", "VARCHAR(10)", "", "NULL or IN ('ICD-10-CM','RxNorm')", "Coding system"),
        ("code", "VARCHAR(20)", "", "NULL", "ICD-10-CM code or RxCUI"),
        ("description", "VARCHAR(200)", "", "NULL", "Normalised concept name"),
        ("attribute", "VARCHAR(100)", "", "NULL", "Duration / dosage details"),
        ("is_negated", "INTEGER", "", "NOT NULL, IN (0,1), default 0", "1 = finding denied (\"no fever\")"),
        ("confidence", "REAL", "", "NOT NULL, 0-1", "Confidence score"),
    ]),
    ("D7", "reports", "REPORT", "M6 (review: M7)", "Generated medical report of an analysis.", [
        ("report_id", "INTEGER", "PK", "AUTOINCREMENT", "Report identifier"),
        ("analysis_id", "INTEGER", "FK, AK", "NOT NULL, UNIQUE -> analyses, CASCADE", "Analysis (1:1)"),
        ("report_json", "TEXT", "", "NOT NULL, json_valid()", "Structured report document"),
        ("generator", "VARCHAR(30)", "", "NOT NULL", "Generator used (template / claude ...)"),
        ("processing_seconds", "REAL", "", "NULL or >= 0", "End-to-end processing time"),
        ("is_reviewed", "INTEGER", "", "NOT NULL, IN (0,1), default 0", "Doctor sign-off flag"),
        ("reviewed_by", "INTEGER", "FK", "NULL -> users, ON DELETE SET NULL", "Reviewing doctor"),
        ("created_at", "TIMESTAMP", "", "NOT NULL, default now", "Creation time"),
    ]),
    ("D8", "audit_logs", "AUDIT_LOG", "All (via auth.audit)", "Append-only audit trail.", [
        ("log_id", "INTEGER", "PK", "AUTOINCREMENT", "Log entry identifier"),
        ("user_id", "INTEGER", "FK", "NULL -> users, ON DELETE SET NULL", "Acting user (NULL if anonymous)"),
        ("action", "VARCHAR(40)", "", "NOT NULL", "Action code, e.g. LOGIN_FAILED"),
        ("entity_type", "VARCHAR(20)", "", "NULL", "Type of object acted on"),
        ("entity_id", "VARCHAR(20)", "", "NULL", "Identifier of object"),
        ("ip_address", "VARCHAR(45)", "", "NULL", "Client IP (IPv4/IPv6)"),
        ("details", "TEXT", "", "NULL", "Additional information"),
        ("logged_at", "TIMESTAMP", "", "NOT NULL, default now", "Time of the action"),
    ]),
]


def verify():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA.read_text())
    for _, table, _, _, _, cols in TABLES:
        physical = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
        documented = [c[0] for c in cols]
        assert physical == documented, f"{table}: schema {physical} != documented {documented}"
    conn.close()
    return True
