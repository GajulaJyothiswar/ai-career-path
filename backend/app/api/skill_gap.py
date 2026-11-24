"""Skill-gap analysis endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Career, SkillGapReport
from app.services.profile_service import get_or_create_profile
from app.services.skill_gap_service import analyse_skill_gap
from app.utils.errors import ApiError
from .decorators import roles_required

bp = Blueprint("skill_gap", __name__, url_prefix="/skill-gap")


def _career_from_payload(payload: dict) -> Career:
    career = None
    if payload.get("career_id") is not None:
        try:
            career = db.session.get(Career, int(payload["career_id"]))
        except (TypeError, ValueError):
            career = None
    elif payload.get("slug"):
        career = Career.query.filter_by(slug=payload["slug"], is_active=True).first()
    if career is None or not career.is_active:
        raise ApiError("An active career_id or slug is required.", 400, "validation_error")
    return career


@bp.post("/generate")
@login_required
@roles_required("student")
def generate():
    profile = get_or_create_profile(current_user)
    payload = request.get_json(silent=True) or {}
    career = _career_from_payload(payload)
    report, analysis = analyse_skill_gap(profile, career)
    return jsonify(
        {
            "message": "Skill-gap analysis completed.",
            "report": report.to_dict() if report else None,
            "analysis": analysis,
        }
    )


@bp.get("")
@login_required
@roles_required("student")
def list_reports():
    profile = get_or_create_profile(current_user)
    reports = (
        SkillGapReport.query.filter_by(student_profile_id=profile.id)
        .order_by(SkillGapReport.created_at.desc())
        .limit(30)
        .all()
    )
    return jsonify({"reports": [report.to_dict() for report in reports]})


@bp.get("/<int:report_id>")
@login_required
@roles_required("student")
def get_report(report_id: int):
    profile = get_or_create_profile(current_user)
    report = db.session.get(SkillGapReport, report_id)
    if report is None or report.student_profile_id != profile.id:
        raise ApiError("Skill-gap report not found.", 404, "not_found")
    return jsonify({"report": report.to_dict()})
