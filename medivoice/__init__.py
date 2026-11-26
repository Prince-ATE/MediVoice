"""
MediVoice - AI-Powered Medical Transcription and Reporting System
=================================================================
Application factory.  ``create_app()`` wires together configuration,
database, secure storage, CSRF protection, security headers and the
eight functional modules (Flask blueprints):

    M1 auth           - authentication & role-based access   (DFD P1)
    M2 consultations  - patient registration & audio upload  (DFD P2)
    M3 / M4 services.speech      - transcription / translation (P3 / P4)
    M5 services.medical_nlp      - medical entity extraction   (P5)
    M6 services.report_generator - report generation           (P6)
    M7 reports        - report management & delivery          (DFD P7)
    M8 admin          - administration & audit                (DFD P8)
"""
import secrets
from pathlib import Path

import click
from flask import Flask, g, render_template, request
from flask_wtf.csrf import CSRFError, CSRFProtect

from . import db
from .config import Config
from .storage import SecureStorage

__version__ = "2.0.0"
csrf = CSRFProtect()


def _persistent_secret(instance_dir):
    """Generate the Flask signing key once and keep it in the instance folder."""
    path = Path(instance_dir) / "flask_secret.key"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip()


def _ensure_admin(app):
    """Create the first administrator account on an empty database."""
    from .auth import hash_password
    conn = db.connect(app.config["DATABASE_PATH"])
    try:
        # jobs are held in memory, so anything unfinished at start-up was interrupted
        with conn:
            conn.execute("UPDATE audio_files SET status = 'ERROR', error_message = "
                         "'Interrupted by a server restart - please retry', completed_at = CURRENT_TIMESTAMP "
                         "WHERE status NOT IN ('COMPLETED', 'ERROR')")
        if db.count_users(conn) == 0:
            password = app.config["ADMIN_PASSWORD"] or secrets.token_urlsafe(9) + "A1"
            db.create_user(conn, "System Administrator", app.config["ADMIN_EMAIL"],
                           hash_password(password), "admin")
            if not app.config["TESTING"]:
                print("\n" + "=" * 64)
                print(" First run: administrator account created")
                print(f"   e-mail   : {app.config['ADMIN_EMAIL']}")
                print(f"   password : {password}")
                print(" Change it after logging in (Profile > Change password).")
                print("=" * 64 + "\n", flush=True)
    finally:
        conn.close()


def create_app(config_class=Config, **overrides):
    app = Flask(__name__, instance_path=str(Path(config_class.INSTANCE_DIR).resolve()))
    app.config.from_object(config_class)
    app.config.update(overrides)
    Path(app.config["INSTANCE_DIR"]).mkdir(parents=True, exist_ok=True)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _persistent_secret(app.config["INSTANCE_DIR"])

    db.init_db(app.config["DATABASE_PATH"])
    app.teardown_appcontext(db.close_db)
    app.extensions["medivoice_storage"] = SecureStorage(
        app.config["STORAGE_DIR"], Path(app.config["INSTANCE_DIR"]) / "storage.key",
        encrypt=app.config["ENCRYPT_AT_REST"])
    csrf.init_app(app)
    _ensure_admin(app)

    from . import admin, auth, consultations, reports
    for module in (auth, consultations, reports, admin):
        app.register_blueprint(module.bp)

    _register_security_headers(app)
    _register_error_handlers(app)
    _register_template_helpers(app)
    _register_cli(app)
    return app


def _register_security_headers(app):
    @app.after_request
    def set_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; media-src 'self' blob:; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        if g.get("user") and request.endpoint not in ("static",):
            response.headers["Cache-Control"] = "no-store"  # never cache patient data
        return response


def _register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403,
                               message="You do not have permission to access this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("error.html", code=413,
                               message=f"File too large - maximum is {app.config['MAX_UPLOAD_MB']} MB."), 413

    @app.errorhandler(CSRFError)
    def csrf_error(_e):
        return render_template("error.html", code=400,
                               message="Your form expired. Please go back, refresh and try again."), 400

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500,
                               message="Something went wrong. The error has been logged."), 500


def _register_template_helpers(app):
    @app.template_filter("duration")
    def duration(seconds):
        if seconds is None:
            return "-"
        seconds = int(round(float(seconds)))
        return f"{seconds // 60}:{seconds % 60:02d}" if seconds >= 60 else f"{seconds} s"

    @app.template_filter("local")
    def local_time(value):
        """SQLite stores UTC ('YYYY-MM-DD HH:MM:SS'); show it in the server's local time."""
        from datetime import datetime, timezone
        if not value:
            return "-"
        try:
            utc = datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            return value
        return utc.astimezone().strftime("%d %b %Y, %H:%M")

    @app.context_processor
    def inject():
        return {"app_version": __version__}


def _register_cli(app):
    @app.cli.command("create-user")
    @click.option("--name", required=True)
    @click.option("--email", required=True)
    @click.option("--role", type=click.Choice(["doctor", "admin"]), default="doctor")
    @click.password_option()
    def create_user(name, email, role, password):
        """Create a user from the command line."""
        from .auth import hash_password, validate_password
        error = validate_password(password)
        if error:
            raise click.BadParameter(error)
        conn = db.connect(app.config["DATABASE_PATH"])
        db.create_user(conn, name, email, hash_password(password), role)
        conn.close()
        click.echo(f"Created {role} {email}")

    @app.cli.command("reanalyse")
    @click.argument("audio_ids", nargs=-1, type=int)
    @click.option("--all", "all_", is_flag=True, help="re-analyse every consultation with a translation")
    def reanalyse_cmd(audio_ids, all_):
        """Re-run medical analysis and report generation (P5, P6) from stored translations."""
        from .pipeline import reanalyse
        if all_:
            conn = db.connect(app.config["DATABASE_PATH"])
            audio_ids = [r[0] for r in conn.execute(
                "SELECT t.audio_id FROM transcripts t JOIN translations tr ON tr.transcript_id = t.transcript_id")]
            conn.close()
        for audio_id in audio_ids:
            reanalyse(app, audio_id)
            click.echo(f"Re-analysed consultation {audio_id}")

    @app.cli.command("download-model")
    def download_model():
        """Pre-download the Whisper model so the first consultation is fast."""
        from .services.speech import _whisper_model
        cfg = app.config
        for name in dict.fromkeys(filter(None, (cfg["WHISPER_MODEL"], cfg["WHISPER_TRANSCRIBE_MODEL"]))):
            click.echo(f"Downloading Whisper '{name}' (one-time, may take a while)...")
            _whisper_model(name, cfg["WHISPER_DEVICE"], cfg["WHISPER_COMPUTE_TYPE"])
        click.echo("Model(s) ready.")
