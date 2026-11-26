"""
Module 7 - Report Management & Delivery  (DFD process P7)
=========================================================
History list with search / filters, report download in PDF, JSON and HTML,
print view, clinician review sign-off, deletion, and REST endpoints for
retrieving reports individually or in batches (FR-9, FR-10).
"""
import json
import re

from flask import (Blueprint, Response, current_app, flash, g, jsonify, redirect, render_template,
                   request, url_for)

from . import db
from .auth import audit, login_required
from .consultations import get_owned_consultation
from .services.pdf_export import render_pdf

bp = Blueprint("reports", __name__)

STATUSES = ("PENDING", "TRANSCRIBED", "TRANSLATED", "ANALYZED", "COMPLETED", "ERROR")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _filters():
    """Read and validate the search form (invalid values are ignored)."""
    q = (request.args.get("q") or "").strip()[:60]
    status = request.args.get("status") or None
    status = status if status in STATUSES else None
    date_from = request.args.get("from") or None
    date_to = request.args.get("to") or None
    date_from = date_from if date_from and _DATE.match(date_from) else None
    date_to = date_to if date_to and _DATE.match(date_to) else None
    return {"query": q, "status": status, "date_from": date_from, "date_to": date_to}


def _scope():
    return None if g.user["role"] == "admin" else g.user["user_id"]


def _completed_consultation(audio_id):
    get_owned_consultation(audio_id)
    c = db.get_consultation(db.get_db(), audio_id)
    if not c["report"]:
        flash("The report for this consultation is not ready yet.", "error")
        return None
    return c


def _download_name(c, ext):
    return f"MediVoice_{c['patient_id']}_report{c['report_id']}.{ext}"


@bp.route("/reports")
@login_required
def history():
    filters = _filters()
    rows = db.search_consultations(db.get_db(), user_id=_scope(), **filters)
    return render_template("reports.html", rows=rows, filters=filters, statuses=STATUSES)


@bp.route("/reports/<int:audio_id>/pdf")
@login_required
def download_pdf(audio_id):
    c = _completed_consultation(audio_id)
    if c is None:
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    audit("REPORT_DOWNLOADED", "report", c["report_id"], details="pdf")
    return Response(render_pdf(c), mimetype="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{_download_name(c, "pdf")}"'})


@bp.route("/reports/<int:audio_id>/json")
@login_required
def download_json(audio_id):
    c = _completed_consultation(audio_id)
    if c is None:
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    audit("REPORT_DOWNLOADED", "report", c["report_id"], details="json")
    payload = {"report_id": c["report_id"], "patient_id": c["patient_id"],
               "generator": c["generator"], "created_at": c["report_created_at"],
               "report": c["report"],
               "entities": [{k: e[k] for k in ("category", "entity_text", "code_system", "code",
                                               "description", "is_negated", "confidence")}
                            for e in c["entities"] if e["category"] != "PHI"]}
    return Response(json.dumps(payload, indent=2, ensure_ascii=False), mimetype="application/json",
                    headers={"Content-Disposition":
                             f'attachment; filename="{_download_name(c, "json")}"'})


@bp.route("/reports/<int:audio_id>/html")
@login_required
def download_html(audio_id):
    c = _completed_consultation(audio_id)
    if c is None:
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    audit("REPORT_DOWNLOADED", "report", c["report_id"], details="html")
    html = render_template("report_print.html", c=c, standalone=True)
    return Response(html, mimetype="text/html", headers={
        "Content-Disposition": f'attachment; filename="{_download_name(c, "html")}"'})


@bp.route("/reports/<int:audio_id>/print")
@login_required
def print_view(audio_id):
    c = _completed_consultation(audio_id)
    if c is None:
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    audit("REPORT_PRINTED", "report", c["report_id"])
    return render_template("report_print.html", c=c, standalone=False)


@bp.route("/reports/<int:audio_id>/review", methods=["POST"])
@login_required
def review(audio_id):
    c = _completed_consultation(audio_id)
    if c is not None:
        db.mark_reviewed(db.get_db(), c["report_id"], g.user["user_id"])
        audit("REPORT_REVIEWED", "report", c["report_id"])
        flash("Report marked as reviewed and signed.", "success")
    return redirect(url_for("consultations.detail", audio_id=audio_id))


@bp.route("/reports/<int:audio_id>/delete", methods=["POST"])
@login_required
def delete(audio_id):
    row = get_owned_consultation(audio_id)
    if row["status"] not in ("COMPLETED", "ERROR"):
        flash("A consultation cannot be deleted while it is still processing.", "error")
        return redirect(url_for("consultations.detail", audio_id=audio_id))
    current_app.extensions["medivoice_storage"].delete(row["stored_path"])
    db.delete_audio(db.get_db(), audio_id)  # cascades to D4-D7
    audit("CONSULTATION_DELETED", "audio_file", audio_id, details=row["patient_id"])
    flash(f"Consultation {row['patient_id']} and all of its data were deleted.", "success")
    return redirect(url_for("reports.history"))


# ---------------------------------------------------------------------------
# REST API (JSON) - individual and batch retrieval
# ---------------------------------------------------------------------------
@bp.route("/api/reports")
@login_required
def api_list():
    rows = db.search_consultations(db.get_db(), user_id=_scope(), **_filters())
    return jsonify({"count": len(rows), "reports": [dict(r) for r in rows]})


@bp.route("/api/reports/<int:audio_id>")
@login_required
def api_get(audio_id):
    get_owned_consultation(audio_id)
    c = db.get_consultation(db.get_db(), audio_id)
    if not c["report"]:
        return jsonify({"error": "Report not ready", "status": c["status"]}), 409
    audit("REPORT_VIEWED", "report", c["report_id"], details="api")
    return jsonify({"report_id": c["report_id"], "patient_id": c["patient_id"],
                    "status": c["status"], "generator": c["generator"], "report": c["report"]})
