"""
Module 8 - Administration & Audit  (DFD process P8)
===================================================
Administrator-only screens: create users and assign roles, activate /
deactivate accounts, reset passwords, view the audit trail and the active
AI-provider configuration.
"""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for

from . import db
from .auth import EMAIL_RULE, PASSWORD_HELP, audit, hash_password, role_required, validate_password

bp = Blueprint("admin", __name__, url_prefix="/admin")

ROLES = ("doctor", "admin")
AUDIT_ACTIONS = ("LOGIN_SUCCESS", "LOGIN_FAILED", "LOGIN_LOCKED", "LOGOUT", "ACCESS_DENIED",
                 "CONSULTATION_UPLOADED", "REPORT_GENERATED", "REPORT_VIEWED", "REPORT_DOWNLOADED",
                 "REPORT_PRINTED", "REPORT_REVIEWED", "REPORT_REANALYSED", "CONSULTATION_DELETED", "CONSULTATION_RETRIED",
                 "USER_CREATED", "USER_ACTIVATED", "USER_DEACTIVATED", "PASSWORD_RESET",
                 "PASSWORD_CHANGED")


@bp.route("/users", methods=["GET", "POST"])
@role_required("admin")
def users():
    conn = db.get_db()
    if request.method == "POST":
        name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        role = request.form.get("role", "doctor")
        password = request.form.get("password", "")
        error = None
        if not 2 <= len(name) <= 100:
            error = "Full name must be 2-100 characters."
        elif not EMAIL_RULE.match(email) or len(email) > 120:
            error = "Please enter a valid e-mail address."
        elif role not in ROLES:
            error = "Invalid role."
        elif db.get_user_by_email(conn, email):
            error = "A user with this e-mail already exists."
        else:
            error = validate_password(password)
        if error:
            flash(error, "error")
        else:
            uid = db.create_user(conn, name, email, hash_password(password), role)
            audit("USER_CREATED", "user", uid, details=f"{email} ({role})")
            flash(f"User {email} created with role '{role}'.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/users.html", users=db.list_users(conn), roles=ROLES,
                           password_help=PASSWORD_HELP)


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    conn = db.get_db()
    user = db.get_user(conn, user_id)
    if user is None:
        flash("User not found.", "error")
    elif user_id == g.user["user_id"]:
        flash("You cannot deactivate your own account.", "error")
    else:
        db.set_user_active(conn, user_id, not user["is_active"])
        audit("USER_DEACTIVATED" if user["is_active"] else "USER_ACTIVATED", "user", user_id)
        flash(f"User {user['email']} {'deactivated' if user['is_active'] else 'activated'}.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/reset", methods=["POST"])
@role_required("admin")
def reset_password(user_id):
    conn = db.get_db()
    user = db.get_user(conn, user_id)
    password = request.form.get("password", "")
    error = "User not found." if user is None else validate_password(password)
    if error:
        flash(error, "error")
    else:
        db.set_user_password(conn, user_id, hash_password(password))
        db.set_user_active(conn, user_id, True)  # also clears a lock-out
        audit("PASSWORD_RESET", "user", user_id)
        flash(f"Password for {user['email']} has been reset.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/audit")
@role_required("admin")
def audit_log():
    action = request.args.get("action")
    action = action if action in AUDIT_ACTIONS else None
    return render_template("admin/audit.html", logs=db.list_audit(db.get_db(), action=action),
                           actions=AUDIT_ACTIONS, selected=action)


@bp.route("/system")
@role_required("admin")
def system():
    cfg = current_app.config
    keys = ("TRANSCRIBE_PROVIDER", "TRANSLATE_PROVIDER", "MEDICAL_NLP_PROVIDER", "REPORT_PROVIDER",
            "WHISPER_MODEL", "WHISPER_TRANSCRIBE_MODEL", "WHISPER_DEVICE", "WHISPER_BEAM_SIZE", "SOURCE_LANGUAGE", "ENCRYPT_AT_REST",
            "MAX_UPLOAD_MB", "MAX_AUDIO_MINUTES", "MAX_LOGIN_ATTEMPTS", "LOCKOUT_MINUTES",
            "PERMANENT_SESSION_LIFETIME")
    return render_template("admin/system.html", settings={k: cfg[k] for k in keys},
                           db_path=cfg["DATABASE_PATH"])
