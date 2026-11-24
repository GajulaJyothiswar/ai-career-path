"""Recommendation generation, saving, feedback and model status endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.ml.predict import model_status
from app.models import Recommendation, StudentFeedback
from app.services.auth_service import log_activity
from app.services.profile_service import get_or_create_profile
from app.services.recommendation.engine import generate_recommendations
from app.utils.errors import ApiError
from app.utils.validators import as_bool, clean_text
from .decorators import roles_required

bp = Blueprint("recommendations", __name__, url_prefix="/recommendations")


@bp.get("/model-status")
@login_required
@roles_required("student")
def get_model_status():
    return jsonify(model_status())


@bp.post("/generate")
@login_required
@roles_required("student")
def generate():
    profile = get_or_create_profile(current_user)
    if not profile.onboarding_completed:
        raise ApiError("Complete your questionnaire before generating recommendations.", 409, "profile_incomplete")
    limit = min(10, max(3, request.args.get("limit", 6, type=int)))
    records, ml_available = generate_recommendations(profile, limit=limit)
    return jsonify(
        {
            "message": "Recommendations generated.",
            "score_type": "compatibility_score",
            "ml_used": ml_available,
            "weights": {"rules": 0.65, "ml": 0.35} if ml_available else {"rules": 1.0, "ml": 0.0},
            "recommendations": [record.to_dict() for record in records],
        }
    )


@bp.get("")
@login_required
@roles_required("student")
def list_recommendations():
    profile = get_or_create_profile(current_user)
    records = (
        Recommendation.query.filter_by(student_profile_id=profile.id)
        .order_by(Recommendation.created_at.desc())
        .limit(30)
        .all()
    )
    return jsonify(
        {
            "score_type": "compatibility_score",
            "recommendations": [record.to_dict() for record in records],
        }
    )


def _owned_recommendation(recommendation_id: int) -> Recommendation:
    profile = get_or_create_profile(current_user)
    record = db.session.get(Recommendation, recommendation_id)
    if record is None or record.student_profile_id != profile.id:
        raise ApiError("Recommendation not found.", 404, "not_found")
    return record


@bp.patch("/<int:recommendation_id>/save")
@login_required
@roles_required("student")
def toggle_save(recommendation_id: int):
    record = _owned_recommendation(recommendation_id)
    payload = request.get_json(silent=True) or {}
    record.is_saved = as_bool(payload.get("is_saved"), not record.is_saved)
    db.session.commit()
    return jsonify({"message": "Recommendation updated.", "recommendation": record.to_dict()})


@bp.post("/<int:recommendation_id>/feedback")
@login_required
@roles_required("student")
def submit_feedback(recommendation_id: int):
    record = _owned_recommendation(recommendation_id)
    payload = request.get_json(silent=True) or {}
    # Match the frontend's strict checkbox check: only an explicit boolean true
    # constitutes per-submission consent. Truthy strings are not sufficient.
    if payload.get("consent_given") is not True:
        raise ApiError("Consent is required before storing feedback.", 400, "consent_required")

    rating = payload.get("rating")
    if rating not in (None, ""):
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            raise ApiError("Rating must be between 1 and 5.", 400, "validation_error")
        if not 1 <= rating <= 5:
            raise ApiError("Rating must be between 1 and 5.", 400, "validation_error")
    else:
        rating = None

    feedback = StudentFeedback(
        student_profile_id=record.student_profile_id,
        recommendation_id=record.id,
        career_id=record.career_id,
        was_useful=as_bool(payload.get("was_useful"), False) if "was_useful" in payload else None,
        rating=rating,
        comment=clean_text(payload.get("comment"), "comment", 1000),
        consent_given=True,
    )
    db.session.add(feedback)
    log_activity(current_user.id, "recommendation_feedback", {"recommendation_id": record.id})
    db.session.commit()
    return jsonify({"message": "Thank you. Your feedback has been recorded for future review."})
