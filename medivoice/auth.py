"""
Module 1 - User Authentication & Authorisation  (DFD process P1)
================================================================
Replaces AWS Cognito for local deployments.

* Passwords are stored only as salted ``scrypt`` hashes (werkzeug.security).
* Accounts lock for ``LOCKOUT_MINUTES`` after ``MAX_LOGIN_ATTEMPTS`` failures
  (brute-force protection).
* Sessions are signed cookies (HttpOnly, SameSite=Lax) that expire after
  ``SESSION_TIMEOUT_MINUTES`` of inactivity.
* Role-based access control: ``@login_required`` and ``@role_required('admin')``.
* Every login, logout and failed attempt is written to the audit trail (D8).
"""
import functools
import re

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

bp = Blueprint("auth", __name__)

PASSWORD_RULE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$")
PASSWORD_HELP = "At least 8 characters with an upper-case letter, a lower-case letter and a digit."
EMAIL_RULE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def hash_password(password):
    return generate_password_hash(password, method="scrypt")


def validate_password(password):
    """Return an error message, or ``None`` if the password is strong enough."""
    return None if PASSWORD_RULE.match(password or "") else PASSWORD_HELP


def client_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "")[:45]


def audit(action, entity_type=None, entity_id=None, details=None, user_id=None):
    """Write one row to D8 AUDIT_LOGS for the current request."""
    uid = user_id if user_id is not None else (g.user["user_id"] if g.get("user") else None)
    db.write_audit(db.get_db(), uid, action, entity_type, entity_id, client_ip(), details)


# ---------------------------------------------------------------------------
# Access-control decorators
# ---------------------------------------------------------------------------
def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @functools.wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                audit("ACCESS_DENIED", details=request.path)
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@bp.before_app_request
def load_logged_in_user():
    """Attach the logged-in user to ``g`` for every request."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        user = db.get_user(db.get_db(), user_id)
        if user is not None and user["is_active"]:
            g.user = user
            session.permanent = True  # refreshes the inactivity timeout
        else:
            session.clear()


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("consultations.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = db.get_db()
        user = db.get_user_by_email(conn, email) if email else None
        cfg = current_app.config

        if user is not None and db.is_locked(conn, user["user_id"]):
            audit("LOGIN_LOCKED", "user", user["user_id"], user_id=user["user_id"])
            flash(f"Account locked after repeated failures. Try again in "
                  f"{cfg['LOCKOUT_MINUTES']} minutes.", "error")
        elif user is None or not user["is_active"] or not check_password_hash(user["password_hash"], password):
            if user is not None:
                db.record_login_failure(conn, user["user_id"], cfg["MAX_LOGIN_ATTEMPTS"],
                                        cfg["LOCKOUT_MINUTES"])
            audit("LOGIN_FAILED", "user", user["user_id"] if user else None,
                  details=f"email={email[:60]}", user_id=user["user_id"] if user else None)
            flash("Invalid e-mail or password.", "error")  # same message: no user enumeration
        else:
            db.record_login_success(conn, user["user_id"])
            session.clear()  # prevents session fixation
            session["user_id"] = user["user_id"]
            session.permanent = True
            audit("LOGIN_SUCCESS", "user", user["user_id"], user_id=user["user_id"])
            target = request.args.get("next", "")
            # only allow local redirects (open-redirect protection)
            if not target.startswith("/") or target.startswith("//"):
                target = url_for("consultations.dashboard")
            return redirect(target)
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    if g.get("user"):
        audit("LOGOUT", "user", g.user["user_id"])
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/profile/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        error = None
        if not check_password_hash(g.user["password_hash"], current):
            error = "Current password is incorrect."
        elif new != confirm:
            error = "New passwords do not match."
        else:
            error = validate_password(new)
        if error:
            flash(error, "error")
        else:
            db.set_user_password(db.get_db(), g.user["user_id"], hash_password(new))
            audit("PASSWORD_CHANGED", "user", g.user["user_id"])
            flash("Password changed successfully.", "success")
            return redirect(url_for("consultations.dashboard"))
    return render_template("auth/change_password.html", password_help=PASSWORD_HELP)
