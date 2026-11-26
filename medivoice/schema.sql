-- =====================================================================
-- MediVoice - AI-Powered Medical Transcription and Reporting System
-- Physical database schema (SQLite 3, normalised to 3NF)
--
-- Data store mapping (same identifiers are used in the DFD and ERD):
--   D1 USERS          D2 PATIENTS        D3 AUDIO_FILES   D4 TRANSCRIPTS
--   D5 TRANSLATIONS   D6 ANALYSES (+ MEDICAL_ENTITIES)   D7 REPORTS
--   D8 AUDIT_LOGS
-- =====================================================================
PRAGMA foreign_keys = ON;

-- D1 : registered system users (doctors and administrators)
CREATE TABLE IF NOT EXISTS users (
    user_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name        VARCHAR(100) NOT NULL CHECK (length(trim(full_name)) >= 2),
    email            VARCHAR(120) NOT NULL UNIQUE COLLATE NOCASE
                         CHECK (email LIKE '%_@_%._%'),
    password_hash    VARCHAR(255) NOT NULL,
    role             VARCHAR(10)  NOT NULL DEFAULT 'doctor'
                         CHECK (role IN ('admin', 'doctor')),
    is_active        INTEGER      NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    failed_attempts  INTEGER      NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until     TIMESTAMP,
    created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login       TIMESTAMP
);

-- D2 : patients whose consultations are recorded
CREATE TABLE IF NOT EXISTS patients (
    patient_id   VARCHAR(8)   PRIMARY KEY CHECK (patient_id GLOB 'PT-[A-Z][A-Z][A-Z][0-9][0-9]'),
    full_name    VARCHAR(100),
    age          INTEGER      CHECK (age IS NULL OR age BETWEEN 0 AND 130),
    gender       VARCHAR(10)  CHECK (gender IS NULL OR gender IN ('Male', 'Female', 'Other')),
    created_by   INTEGER      NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- D3 : uploaded / recorded consultation audio (one row per consultation)
CREATE TABLE IF NOT EXISTS audio_files (
    audio_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id         VARCHAR(8)   NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    user_id            INTEGER      NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    original_filename  VARCHAR(255) NOT NULL,
    stored_path        VARCHAR(255) NOT NULL UNIQUE,
    file_format        VARCHAR(8)   NOT NULL,
    file_size_bytes    INTEGER      NOT NULL CHECK (file_size_bytes > 0),
    duration_seconds   REAL         CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
    is_encrypted       INTEGER      NOT NULL DEFAULT 1 CHECK (is_encrypted IN (0, 1)),
    status             VARCHAR(12)  NOT NULL DEFAULT 'PENDING'
                           CHECK (status IN ('PENDING', 'TRANSCRIBED', 'TRANSLATED',
                                             'ANALYZED', 'COMPLETED', 'ERROR')),
    error_message      TEXT,
    uploaded_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at       TIMESTAMP
);

-- D4 : source-language (Hindi) transcript - 1:1 with audio_files
CREATE TABLE IF NOT EXISTS transcripts (
    transcript_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id       INTEGER     NOT NULL UNIQUE REFERENCES audio_files(audio_id) ON DELETE CASCADE,
    language_code  VARCHAR(5)  NOT NULL DEFAULT 'hi',
    transcript_text TEXT       NOT NULL,
    engine         VARCHAR(30) NOT NULL,
    created_at     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- D5 : English translation - 1:1 with transcripts
CREATE TABLE IF NOT EXISTS translations (
    translation_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    transcript_id    INTEGER     NOT NULL UNIQUE REFERENCES transcripts(transcript_id) ON DELETE CASCADE,
    source_language  VARCHAR(5)  NOT NULL,
    target_language  VARCHAR(5)  NOT NULL DEFAULT 'en',
    translated_text  TEXT        NOT NULL,
    engine           VARCHAR(30) NOT NULL,
    created_at       TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- D6 : medical NLP analysis of a translation - 1:1 with translations
CREATE TABLE IF NOT EXISTS analyses (
    analysis_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    translation_id  INTEGER     NOT NULL UNIQUE REFERENCES translations(translation_id) ON DELETE CASCADE,
    engine          VARCHAR(30) NOT NULL,
    phi_count       INTEGER     NOT NULL DEFAULT 0 CHECK (phi_count >= 0),
    masked_text     TEXT        NOT NULL,
    created_at      TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- D6 (detail) : individual entities found in an analysis - 1:N with analyses
CREATE TABLE IF NOT EXISTS medical_entities (
    entity_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id  INTEGER      NOT NULL REFERENCES analyses(analysis_id) ON DELETE CASCADE,
    category     VARCHAR(20)  NOT NULL
                     CHECK (category IN ('CONDITION', 'SYMPTOM', 'MEDICATION', 'TEST',
                                         'PROCEDURE', 'ANATOMY', 'TIME_EXPRESSION', 'PHI')),
    entity_text  VARCHAR(200) NOT NULL,
    code_system  VARCHAR(10)  CHECK (code_system IS NULL OR code_system IN ('ICD-10-CM', 'RxNorm')),
    code         VARCHAR(20),
    description  VARCHAR(200),
    attribute    VARCHAR(100),
    is_negated   INTEGER      NOT NULL DEFAULT 0 CHECK (is_negated IN (0, 1)),
    confidence   REAL         NOT NULL CHECK (confidence BETWEEN 0 AND 1)
);

-- D7 : generated medical report - 1:1 with analyses
CREATE TABLE IF NOT EXISTS reports (
    report_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id         INTEGER     NOT NULL UNIQUE REFERENCES analyses(analysis_id) ON DELETE CASCADE,
    report_json         TEXT        NOT NULL CHECK (json_valid(report_json)),
    generator           VARCHAR(30) NOT NULL,
    processing_seconds  REAL        CHECK (processing_seconds IS NULL OR processing_seconds >= 0),
    is_reviewed         INTEGER     NOT NULL DEFAULT 0 CHECK (is_reviewed IN (0, 1)),
    reviewed_by         INTEGER     REFERENCES users(user_id) ON DELETE SET NULL,
    created_at          TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- D8 : append-only audit trail of security relevant actions
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER     REFERENCES users(user_id) ON DELETE SET NULL,
    action       VARCHAR(40) NOT NULL,
    entity_type  VARCHAR(20),
    entity_id    VARCHAR(20),
    ip_address   VARCHAR(45),
    details      TEXT,
    logged_at    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------
-- Indexes for the most frequent look-ups (dashboard, search, audit)
-- ---------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_audio_patient   ON audio_files(patient_id);
CREATE INDEX IF NOT EXISTS idx_audio_user      ON audio_files(user_id, uploaded_at);
CREATE INDEX IF NOT EXISTS idx_audio_status    ON audio_files(status);
CREATE INDEX IF NOT EXISTS idx_entity_analysis ON medical_entities(analysis_id, category);
CREATE INDEX IF NOT EXISTS idx_audit_time      ON audit_logs(logged_at);

-- Audit trail is append-only: block UPDATE and DELETE on audit_logs.
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only'); END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'audit_logs is append-only'); END;

-- ---------------------------------------------------------------------
-- View used by the report list (joins the processing chain D3..D7)
-- ---------------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_consultations AS
SELECT a.audio_id, a.patient_id, p.full_name AS patient_name, a.user_id,
       u.full_name AS doctor_name, a.original_filename, a.duration_seconds,
       a.status, a.error_message, a.uploaded_at, a.completed_at,
       r.report_id, r.generator, r.processing_seconds, r.is_reviewed
FROM audio_files a
JOIN patients p          ON p.patient_id = a.patient_id
JOIN users u             ON u.user_id = a.user_id
LEFT JOIN transcripts t  ON t.audio_id = a.audio_id
LEFT JOIN translations tr ON tr.transcript_id = t.transcript_id
LEFT JOIN analyses an    ON an.translation_id = tr.translation_id
LEFT JOIN reports r      ON r.analysis_id = an.analysis_id;
