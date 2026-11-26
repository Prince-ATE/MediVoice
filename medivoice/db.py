"""
Database access layer (SQLite)
==============================
Provides connection handling and every SQL statement used by the
application.  All statements use ``?`` placeholders (parameterised queries)
so user input is never concatenated into SQL - this is the primary defence
against SQL-injection.

Two kinds of connection are used:

* ``get_db()``     - one connection per HTTP request, stored on ``flask.g``
* ``connect()``    - a private connection for the background pipeline thread
"""
import json
import random
import sqlite3
import string
from pathlib import Path

from flask import current_app, g

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------
def connect(db_path):
    """Open a new SQLite connection with foreign keys enforced.

    :param db_path: path of the database file
    :return: ``sqlite3.Connection`` whose rows behave like dictionaries
    """
    conn = sqlite3.connect(str(db_path), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")  # readers do not block writer
    return conn


def get_db():
    """Return the request-scoped connection (created lazily)."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path):
    """Create all tables, indexes, triggers and views (idempotent)."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    with conn:
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.close()


# ---------------------------------------------------------------------------
# D1 USERS
# ---------------------------------------------------------------------------
def create_user(db, full_name, email, password_hash, role="doctor"):
    cur = db.execute(
        "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
        (full_name.strip(), email.strip().lower(), password_hash, role),
    )
    db.commit()
    return cur.lastrowid


def get_user_by_email(db, email):
    return db.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()


def list_users(db):
    return db.execute("SELECT * FROM users ORDER BY role, full_name").fetchall()


def count_users(db):
    return db.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def record_login_failure(db, user_id, max_attempts, lockout_minutes):
    """Increase the failure counter and lock the account when the limit is hit."""
    db.execute(
        """UPDATE users
              SET failed_attempts = failed_attempts + 1,
                  locked_until = CASE WHEN failed_attempts + 1 >= ?
                                      THEN datetime('now', ?) ELSE locked_until END
            WHERE user_id = ?""",
        (max_attempts, f"+{int(lockout_minutes)} minutes", user_id),
    )
    db.commit()


def record_login_success(db, user_id):
    db.execute(
        """UPDATE users SET failed_attempts = 0, locked_until = NULL,
                            last_login = CURRENT_TIMESTAMP WHERE user_id = ?""",
        (user_id,),
    )
    db.commit()


def is_locked(db, user_id):
    row = db.execute(
        "SELECT locked_until > datetime('now') FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    return bool(row and row[0])


def set_user_active(db, user_id, active):
    db.execute("UPDATE users SET is_active = ?, failed_attempts = 0, locked_until = NULL "
               "WHERE user_id = ?", (1 if active else 0, user_id))
    db.commit()


def set_user_password(db, user_id, password_hash):
    db.execute("UPDATE users SET password_hash = ? WHERE user_id = ?", (password_hash, user_id))
    db.commit()


# ---------------------------------------------------------------------------
# D2 PATIENTS
# ---------------------------------------------------------------------------
def new_patient_id(db):
    """Generate a unique patient id of the form PT-ABC12."""
    while True:
        pid = "PT-" + "".join(random.choices(string.ascii_uppercase, k=3)) + \
              "".join(random.choices(string.digits, k=2))
        if not db.execute("SELECT 1 FROM patients WHERE patient_id = ?", (pid,)).fetchone():
            return pid


def create_patient(db, created_by, full_name=None, age=None, gender=None):
    pid = new_patient_id(db)
    db.execute(
        "INSERT INTO patients (patient_id, full_name, age, gender, created_by) VALUES (?, ?, ?, ?, ?)",
        (pid, full_name or None, age, gender or None, created_by),
    )
    db.commit()
    return pid


def get_patient(db, patient_id):
    return db.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()


def update_patient_demographics(db, patient_id, full_name=None, age=None, gender=None):
    """Fill demographic fields only where they are still empty."""
    db.execute(
        """UPDATE patients SET full_name = COALESCE(full_name, ?),
                               age = COALESCE(age, ?),
                               gender = COALESCE(gender, ?)
            WHERE patient_id = ?""",
        (full_name, age, gender, patient_id),
    )
    db.commit()


# ---------------------------------------------------------------------------
# D3 AUDIO_FILES
# ---------------------------------------------------------------------------
def create_audio(db, patient_id, user_id, original_filename, stored_path,
                 file_format, file_size_bytes, duration_seconds, is_encrypted):
    cur = db.execute(
        """INSERT INTO audio_files (patient_id, user_id, original_filename, stored_path,
                                    file_format, file_size_bytes, duration_seconds, is_encrypted)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (patient_id, user_id, original_filename, stored_path, file_format,
         file_size_bytes, duration_seconds, 1 if is_encrypted else 0),
    )
    db.commit()
    return cur.lastrowid


def get_audio(db, audio_id):
    return db.execute("SELECT * FROM audio_files WHERE audio_id = ?", (audio_id,)).fetchone()


def set_audio_status(db, audio_id, status, error_message=None):
    completed = status in ("COMPLETED", "ERROR")
    db.execute(
        """UPDATE audio_files SET status = ?, error_message = ?,
                  completed_at = CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE completed_at END
            WHERE audio_id = ?""",
        (status, error_message, 1 if completed else 0, audio_id),
    )
    db.commit()


def delete_audio(db, audio_id):
    """Delete a consultation; ON DELETE CASCADE removes D4-D7 rows."""
    db.execute("DELETE FROM audio_files WHERE audio_id = ?", (audio_id,))
    db.commit()


# ---------------------------------------------------------------------------
# D4 TRANSCRIPTS / D5 TRANSLATIONS / D6 ANALYSES / D7 REPORTS
# ---------------------------------------------------------------------------
def save_transcript(db, audio_id, text, language_code, engine):
    cur = db.execute(
        "INSERT INTO transcripts (audio_id, transcript_text, language_code, engine) VALUES (?, ?, ?, ?)",
        (audio_id, text, language_code, engine),
    )
    db.commit()
    return cur.lastrowid


def save_translation(db, transcript_id, text, source_language, engine, target_language="en"):
    cur = db.execute(
        """INSERT INTO translations (transcript_id, translated_text, source_language,
                                     target_language, engine) VALUES (?, ?, ?, ?, ?)""",
        (transcript_id, text, source_language, target_language, engine),
    )
    db.commit()
    return cur.lastrowid


def save_analysis(db, translation_id, engine, masked_text, entities):
    """Insert an analysis header row and all of its entity rows atomically."""
    with db:  # single transaction
        cur = db.execute(
            "INSERT INTO analyses (translation_id, engine, phi_count, masked_text) VALUES (?, ?, ?, ?)",
            (translation_id, engine, sum(1 for e in entities if e["category"] == "PHI"), masked_text),
        )
        analysis_id = cur.lastrowid
        db.executemany(
            """INSERT INTO medical_entities (analysis_id, category, entity_text, code_system,
                                             code, description, attribute, is_negated, confidence)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [(analysis_id, e["category"], e["text"][:200], e.get("code_system"), e.get("code"),
              e.get("description"), (e.get("attribute") or None) and e["attribute"][:100],
              1 if e.get("negated") else 0, round(float(e.get("confidence", 1.0)), 3))
             for e in entities],
        )
    return analysis_id


def save_report(db, analysis_id, report, generator, processing_seconds):
    cur = db.execute(
        """INSERT INTO reports (analysis_id, report_json, generator, processing_seconds)
           VALUES (?, ?, ?, ?)""",
        (analysis_id, json.dumps(report, ensure_ascii=False), generator, processing_seconds),
    )
    db.commit()
    return cur.lastrowid


def mark_reviewed(db, report_id, user_id):
    db.execute("UPDATE reports SET is_reviewed = 1, reviewed_by = ? WHERE report_id = ?",
               (user_id, report_id))
    db.commit()


def get_consultation(db, audio_id):
    """Return every artefact of one consultation (D2..D7) as a dict."""
    row = db.execute(
        """SELECT a.*, p.full_name AS patient_name, p.age AS patient_age, p.gender AS patient_gender,
                  u.full_name AS doctor_name,
                  t.transcript_id, t.transcript_text, t.engine AS transcript_engine,
                  tr.translation_id, tr.translated_text, tr.engine AS translation_engine,
                  an.analysis_id, an.masked_text, an.phi_count, an.engine AS analysis_engine,
                  r.report_id, r.report_json, r.generator, r.processing_seconds,
                  r.is_reviewed, r.created_at AS report_created_at
             FROM audio_files a
             JOIN patients p ON p.patient_id = a.patient_id
             JOIN users u ON u.user_id = a.user_id
             LEFT JOIN transcripts t ON t.audio_id = a.audio_id
             LEFT JOIN translations tr ON tr.transcript_id = t.transcript_id
             LEFT JOIN analyses an ON an.translation_id = tr.translation_id
             LEFT JOIN reports r ON r.analysis_id = an.analysis_id
            WHERE a.audio_id = ?""",
        (audio_id,),
    ).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["report"] = json.loads(data["report_json"]) if data.get("report_json") else None
    data["entities"] = []
    if data.get("analysis_id"):
        data["entities"] = [dict(r) for r in db.execute(
            "SELECT * FROM medical_entities WHERE analysis_id = ? ORDER BY category, confidence DESC",
            (data["analysis_id"],))]
    return data


def search_consultations(db, user_id=None, query=None, status=None, date_from=None, date_to=None,
                         limit=200):
    """Search the consultation list (FR-10: filter by patient, status, dates).

    ``user_id=None`` means *all users* (administrator view).
    """
    sql = "SELECT * FROM v_consultations WHERE 1 = 1"
    params = []
    if user_id is not None:
        sql += " AND user_id = ?"
        params.append(user_id)
    if query:
        sql += " AND (patient_id LIKE ? OR patient_name LIKE ? OR original_filename LIKE ?)"
        like = f"%{query.strip()}%"
        params += [like, like, like]
    if status:
        sql += " AND status = ?"
        params.append(status)
    if date_from:
        sql += " AND date(uploaded_at) >= date(?)"
        params.append(date_from)
    if date_to:
        sql += " AND date(uploaded_at) <= date(?)"
        params.append(date_to)
    sql += " ORDER BY uploaded_at DESC, audio_id DESC LIMIT ?"
    params.append(limit)
    return db.execute(sql, params).fetchall()


def dashboard_stats(db, user_id=None):
    where, params = ("WHERE user_id = ?", [user_id]) if user_id is not None else ("", [])
    row = db.execute(
        f"""SELECT COUNT(*) AS total,
                   SUM(status = 'COMPLETED') AS completed,
                   SUM(status = 'ERROR') AS failed,
                   SUM(status NOT IN ('COMPLETED', 'ERROR')) AS in_progress,
                   COUNT(DISTINCT patient_id) AS patients,
                   AVG(processing_seconds) AS avg_seconds
              FROM v_consultations {where}""",
        params,
    ).fetchone()
    return {k: (row[k] or 0) for k in row.keys()}


# ---------------------------------------------------------------------------
# D8 AUDIT_LOGS
# ---------------------------------------------------------------------------
def write_audit(db, user_id, action, entity_type=None, entity_id=None, ip_address=None, details=None):
    db.execute(
        """INSERT INTO audit_logs (user_id, action, entity_type, entity_id, ip_address, details)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, action, entity_type, None if entity_id is None else str(entity_id),
         ip_address, details),
    )
    db.commit()


def list_audit(db, limit=300, action=None):
    sql = """SELECT l.*, u.full_name, u.email FROM audit_logs l
             LEFT JOIN users u ON u.user_id = l.user_id"""
    params = []
    if action:
        sql += " WHERE l.action = ?"
        params.append(action)
    sql += " ORDER BY l.log_id DESC LIMIT ?"
    params.append(limit)
    return db.execute(sql, params).fetchall()
