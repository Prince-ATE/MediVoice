"""
Module 0 - Configuration
========================
Central place for every tunable setting of MediVoice.

All values are read from environment variables (optionally loaded from a
``.env`` file) so that the same code runs on a developer laptop, in Docker,
or against AWS without modification.

Provider switches
-----------------
MediVoice uses a *provider* (strategy) pattern for every AI stage, so each
stage can run fully offline on the local machine (default) or on AWS:

=====================  ==========================  ===============================
Stage (DFD process)    Local provider (default)    Cloud provider (optional)
=====================  ==========================  ===============================
P3 Transcription       ``whisper`` (faster-whisper) ``aws`` (Amazon Transcribe)
P4 Translation         ``whisper`` (Whisper task)  ``aws`` (Amazon Translate)
P5 Medical analysis    ``local`` (lexicon NLP)     ``aws`` (Comprehend Medical)
P6 Report generation   ``template`` (rule based)   ``claude`` / ``bedrock``
=====================  ==========================  ===============================
"""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env(name, default=None):
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_int(name, default):
    try:
        return int(_env(name, default))
    except (TypeError, ValueError):
        return default


def _env_bool(name, default=False):
    return str(_env(name, default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    """Default (development) configuration."""

    # ---- Flask / security -------------------------------------------------
    INSTANCE_DIR = Path(_env("MEDIVOICE_INSTANCE_DIR", BASE_DIR / "instance"))
    SECRET_KEY = _env("FLASK_SECRET_KEY")  # generated & persisted if missing
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = _env_int("SESSION_TIMEOUT_MINUTES", 30) * 60
    WTF_CSRF_TIME_LIMIT = None  # token valid for the life of the session
    MAX_LOGIN_ATTEMPTS = _env_int("MAX_LOGIN_ATTEMPTS", 5)
    LOCKOUT_MINUTES = _env_int("LOCKOUT_MINUTES", 15)

    # ---- Storage ----------------------------------------------------------
    DATABASE_PATH = Path(_env("DATABASE_PATH", INSTANCE_DIR / "medivoice.db"))
    STORAGE_DIR = Path(_env("STORAGE_DIR", INSTANCE_DIR / "storage"))
    ENCRYPT_AT_REST = _env_bool("ENCRYPT_AT_REST", True)

    # ---- Upload validation (FR-2) ----------------------------------------
    MAX_UPLOAD_MB = _env_int("MAX_UPLOAD_SIZE_MB", 50)
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    MAX_AUDIO_MINUTES = _env_int("MAX_AUDIO_MINUTES", 60)
    ALLOWED_EXTENSIONS = set(
        _env("ALLOWED_EXTENSIONS", "mp3,wav,m4a,aac,ogg,webm,flac").split(",")
    )

    # ---- AI providers -----------------------------------------------------
    TRANSCRIBE_PROVIDER = _env("TRANSCRIBE_PROVIDER", "whisper")
    TRANSLATE_PROVIDER = _env("TRANSLATE_PROVIDER", "whisper")
    MEDICAL_NLP_PROVIDER = _env("MEDICAL_NLP_PROVIDER", "local")
    REPORT_PROVIDER = _env("REPORT_PROVIDER", "template")
    SOURCE_LANGUAGE = _env("SOURCE_LANGUAGE", "hi")

    # model used for translation (and transcription unless overridden below)
    WHISPER_MODEL = _env("WHISPER_MODEL", "medium")
    # optional separate model for Hindi transcription, e.g. large-v3-turbo
    WHISPER_TRANSCRIBE_MODEL = _env("WHISPER_TRANSCRIBE_MODEL")
    # auto = NVIDIA GPU (cuda) > Apple GPU (mps) > CPU
    WHISPER_DEVICE = _env("WHISPER_DEVICE", "auto")
    WHISPER_COMPUTE_TYPE = _env("WHISPER_COMPUTE_TYPE", "int8")  # used for an explicit device
    WHISPER_BEAM_SIZE = _env_int("WHISPER_BEAM_SIZE", 5)

    # Optional Claude API provider (REPORT_PROVIDER=claude)
    CLAUDE_MODEL = _env("CLAUDE_MODEL", "claude-opus-5-5")

    # Optional AWS providers (only used when a provider is set to aws/bedrock)
    AWS_REGION = _env("AWS_REGION", "us-east-1")
    S3_BUCKET_NAME = _env("S3_BUCKET_NAME")
    BEDROCK_MODEL_ID = _env("BEDROCK_MODEL_ID", "anthropic.claude-opus-5-5")

    # ---- First-run administrator account ---------------------------------
    ADMIN_EMAIL = _env("ADMIN_EMAIL", "admin@medivoice.local")
    ADMIN_PASSWORD = _env("ADMIN_PASSWORD")  # random one is printed if unset

    TESTING = False


class TestConfig(Config):
    """Configuration used by the automated test-suite."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    TRANSCRIBE_PROVIDER = "mock"
    TRANSLATE_PROVIDER = "mock"
    REPORT_PROVIDER = "template"
    SECRET_KEY = secrets.token_hex(16)
