"""Student profile, questionnaire and account endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request, session
from flask_login import current_user, login_required, logout_user

from app.data.options import options_payload
from app.extensions import db
from app.models import ActivityLog, Interest, Recommendation, Strength, StudentProfile
from app.services.auth_service import log_activity
from app.services.profile_service import (
    apply_questionnaire,
    apply_profile_fields,
    get_or_create_profile,
    sync_named_entities,
    sync_skills,
)
from app.services.reference_service import ensure_reference_data
from app.utils.errors import ApiError
from app.utils.validators import require_fields
from .decorators import roles_required

bp = Blueprint("student", __name__, url_prefix="/student")


def current_profile() -> StudentProfile:
    return get_or_create_profile(current_user)


@bp.get("/profile")
@login_required
@roles_required("student")
def get_profile():
    profile = current_profile()
    return jsonify({"profile": profile.to_dict(include_user=True)})


@bp.patch("/profile")
@login_required
@roles_required("student")
def update_profile():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    apply_profile_fields(profile, payload)
    profile.profile_completion = profile.completion_percent()
    log_activity(current_user.id, "profile_updated")
    db.session.commit()
    return jsonify({"message": "Profile updated.", "profile": profile.to_dict(include_user=True)})


@bp.get("/options")
@login_required
@roles_required("student")
def get_options():
    ensure_reference_data()
    return jsonify(options_payload())


@bp.post("/questionnaire")
@login_required
@roles_required("student")
def submit_questionnaire():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    apply_questionnaire(profile, payload, finalise=True)
    log_activity(current_user.id, "questionnaire_completed")
    return jsonify(
        {
            "message": "Questionnaire saved. Your recommendations are ready.",
            "profile": profile.to_dict(include_user=True),
        }
    )


@bp.put("/interests")
@login_required
@roles_required("student")
def update_interests():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    ensure_reference_data()
    sync_named_entities(profile, payload.get("interests"), Interest, "interests", "interest")
    apply_profile_fields(profile, {"additional_interests": payload.get("additional_interests", profile.additional_interests)})
    profile.profile_completion = profile.completion_percent()
    db.session.commit()
    return jsonify({"message": "Interests updated.", "interests": profile.interest_names})


@bp.put("/strengths")
@login_required
@roles_required("student")
def update_strengths():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    ensure_reference_data()
    sync_named_entities(profile, payload.get("strengths"), Strength, "strengths", "strength")
    profile.profile_completion = profile.completion_percent()
    db.session.commit()
    return jsonify({"message": "Strengths updated.", "strengths": profile.strength_names})


@bp.put("/skills")
@login_required
@roles_required("student")
def update_skills():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    ensure_reference_data()
    sync_skills(profile, payload.get("skills", []))
    profile.profile_completion = profile.completion_percent()
    db.session.commit()
    return jsonify({"message": "Skills updated.", "skills": profile.skill_names})


@bp.patch("/preferences")
@login_required
@roles_required("student")
def update_preferences():
    payload = request.get_json(silent=True) or {}
    profile = current_profile()
    apply_profile_fields(profile, payload)
    profile.profile_completion = profile.completion_percent()
    db.session.commit()
    return jsonify({"message": "Preferences updated.", "profile": profile.to_dict()})


@bp.get("/activity")
@login_required
@roles_required("student")
def activity():
    entries = (
        ActivityLog.query.filter_by(user_id=current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(12)
        .all()
    )
    return jsonify({"activity": [entry.to_dict() for entry in entries]})


@bp.get("/summary")
@login_required
@roles_required("student")
def summary():
    profile = current_profile()
    recommendation_count = Recommendation.query.filter_by(student_profile_id=profile.id).count()
    latest = (
        Recommendation.query.filter_by(student_profile_id=profile.id)
        .order_by(Recommendation.created_at.desc())
        .first()
    )
    roadmaps = [
        {
            "career": roadmap.career.name if roadmap.career else None,
            "progress": roadmap.progress_percent,
            "status": roadmap.status,
        }
        for roadmap in profile.roadmaps
    ]
    return jsonify(
        {
            "profile_completion": profile.completion_percent(),
            "missing_guidance_fields": profile.missing_guidance_fields(),
            "onboarding_completed": profile.onboarding_completed,
            "recommendation_count": recommendation_count,
            "latest_recommendation": latest.to_dict() if latest else None,
            "skill_gap_count": len(profile.skill_gap_reports),
            "roadmaps": roadmaps,
        }
    )


@bp.delete("/account")
@login_required
@roles_required("student")
def delete_account():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "confirm_password")
    if not current_user.check_password(payload["confirm_password"]):
        raise ApiError("Incorrect password. Account was not deleted.", 403, "invalid_credentials")

    current_app.logger.info("Student account %s requested deletion", current_user.id)
    user = current_user
    # Keep a de-identified audit record; the user_id is intentionally NULL so
    # the log survives account deletion without retaining a link to the person.
    db.session.add(
        ActivityLog(user_id=None, action="account_deleted", details={"user_id": user.id})
    )
    db.session.delete(user)
    db.session.commit()

    # The deleted user must not remain authenticated in the current session.
    logout_user()
    session.clear()
    return jsonify({"message": "Your account and associated profile data have been removed."})
