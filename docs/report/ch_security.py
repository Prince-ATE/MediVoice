"""Chapter 10 Security mechanisms."""
from .facts import FIGURES


def chapter_security(r):
    r.chapter_heading("Security Mechanisms")
    r.para(
        "A consultation recording is among the most sensitive personal data. Security was therefore "
        "designed in layers (defence in depth): network, application, user, data and audit. Each "
        "measure below is implemented in the delivered code and most are verified by automated tests.")
    r.figure(FIGURES / "fig_network.png", "Network deployment and firewall boundaries")

    r.h2("10.1 Network Security and Firewall")
    r.bullets([
        ("Local binding by default", "the server listens on 127.0.0.1:5000, which is not reachable from "
         "any other computer; exposing it requires an explicit `--host` option."),
        ("Host firewall", "for multi-user use on a clinic LAN, the operating-system firewall (Windows "
         "Defender Firewall, macOS Application Firewall or ufw on Linux) allows inbound connections only "
         "on the HTTPS port of the reverse proxy and only from the clinic subnet; all other inbound ports "
         "are closed. Example for Linux: `ufw default deny incoming`, `ufw allow from 192.168.1.0/24 to "
         "any port 443 proto tcp`."),
        ("HTTPS", "across a network the application is placed behind a TLS reverse proxy (e.g. Nginx or "
         "Caddy) and `SESSION_COOKIE_SECURE=true` is set so cookies are sent only over HTTPS."),
        ("No outbound traffic by default", "with local providers no patient data leaves the machine; the "
         "firewall can block all outbound traffic except, optionally, HTTPS to the cloud provider endpoints "
         "if a cloud provider is enabled."),
        ("Application-level filtering", "the Content-Security-Policy acts as a browser-side firewall: "
         "scripts, styles, media and form targets are restricted to the application itself, framing is "
         "forbidden (clickjacking) and plug-ins are disabled."),
    ])

    r.h2("10.2 User Authentication")
    r.bullets([
        "Passwords are never stored; only salted **scrypt** hashes (memory-hard, resistant to GPU "
        "cracking) are kept in users.password_hash.",
        "Password policy: at least 8 characters with upper-case, lower-case and digit, enforced for new "
        "users, resets and password changes.",
        "Brute-force protection: after 5 consecutive failures the account is locked for 15 minutes "
        "(configurable); the counter resets on success; admins can unlock by resetting the password.",
        "No user enumeration: the same message is shown for an unknown e-mail and a wrong password.",
        "Session security: signed session cookie (HttpOnly, SameSite=Lax, Secure over HTTPS), new session "
        "on login (session fixation prevention), 30-minute inactivity timeout, logout by POST with CSRF token.",
        "First-run administrator password is random and printed once on the server console.",
    ])

    r.h2("10.3 Authorisation - User Profiles and Access Rights")
    r.table(["Function", "Doctor", "Administrator"], [
        ["Log in, change own password", "Yes", "Yes"],
        ["Create consultation (upload / record / type)", "Yes", "Yes"],
        ["View, download, print, review, delete consultation", "Own only", "All"],
        ["Search history / REST API", "Own only", "All"],
        ["Create users, activate/deactivate, reset passwords", "No", "Yes"],
        ["View audit trail and system settings", "No", "Yes"],
    ], caption="User profiles and access rights", widths=[9.0, 3.4, 3.4])
    r.para(
        "Roles are stored in users.role (CHECK constraint allows only 'admin' and 'doctor'). The "
        "decorators @login_required and @role_required('admin') protect views, and "
        "get_owned_consultation() checks ownership of every consultation-level action (insecure direct "
        "object reference prevention). Denied attempts return 403 and are written to the audit trail.")

    r.h2("10.4 Database and Data Security")
    r.bullets([
        ("Encryption at rest", "audio files are encrypted with Fernet (AES-128 in CBC mode with "
         "HMAC-SHA256 authentication). The key is generated on first run and stored in "
         "instance/storage.key with owner-only permissions; tampered files fail to decrypt."),
        ("Minimal plaintext lifetime", "decrypted audio is written to a temporary file only while the "
         "speech model reads it and is deleted immediately afterwards."),
        ("PHI de-identification", "names, ages, phone numbers, e-mails and dates are detected and a masked "
         "copy of the text is stored; only the masked view needs to be shared for analytics."),
        ("SQL injection prevention", "every statement uses ? placeholders; no SQL is built from user "
         "text (ST-17)."),
        ("Integrity constraints", "PK, FK, UNIQUE, CHECK and json_valid() constraints keep data "
         "consistent; cascading deletes remove all derived data of a deleted consultation."),
        ("Audit trail integrity", "triggers reject UPDATE and DELETE on audit_logs, so the trail is "
         "append-only even for code with database access (UT-19)."),
        ("Secrets management", ".env, keys and the instance folder are excluded from Git; the AWS keys of "
         "the old prototype were removed from the code base."),
        ("Backup", "the whole state is the instance/ folder (database, storage, keys) and can be backed "
         "up as one encrypted archive; the key must be backed up separately from the data."),
    ])

    r.h2("10.5 Web Application Security (OWASP Top 10)")
    r.table(["OWASP 2021 risk", "Measure in MediVoice"], [
        ["A01 Broken access control", "login_required, role_required, ownership checks, 403 + audit (ST-09, ST-10)"],
        ["A02 Cryptographic failures", "scrypt password hashes, Fernet encryption at rest, HTTPS recommended"],
        ["A03 Injection", "parameterised SQL, Jinja2 auto-escaping (ST-16, ST-17), no shell commands with user input"],
        ["A04 Insecure design", "threat-driven design, least privilege, append-only audit"],
        ["A05 Security misconfiguration", "debug off by default, security headers, local binding, no default password"],
        ["A06 Vulnerable components", "pinned dependency versions, few dependencies, bundled front-end libraries"],
        ["A07 Identification & authentication failures", "lock-out, password policy, session fixation prevention, timeout"],
        ["A08 Software & data integrity failures", "CSRF tokens on every POST form, authenticated encryption"],
        ["A09 Logging & monitoring failures", "audit trail of security events, server log of pipeline errors"],
        ["A10 Server-side request forgery", "no user-supplied URLs are fetched"],
    ], caption="OWASP Top 10 coverage", widths=[5.0, 10.8], size=9.5)
    r.h2("10.6 Other Measures")
    r.bullets([
        "Upload hardening: size limit at the framework level, extension allow-list, decode check, "
        "server-generated file names.",
        "Open-redirect prevention after login (ST-15).",
        "Cache-Control: no-store on authenticated pages, so patient data is not left in browser caches.",
        "Reports carry an 'AI-generated, to be reviewed' note and a review sign-off, supporting clinical "
        "accountability.",
    ])
