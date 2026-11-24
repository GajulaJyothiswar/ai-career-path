"""Student learning-roadmap endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Career, LearningRoadmap
from app.services.profile_service import get_or_create_profile
from app.services.roadmap_service import generate_roadmap, update_task_status
from app.utils.errors import ApiError
from .decorators import roles_required

bp = Blueprint("roadmaps", __name__, url_prefix="/roadmaps")


def _career_from_payload(payload: dict) -> Career:
    career = None
    raw_id = payload.get("career_id")
    if raw_id is not None:
        try:
            career = db.session.get(Career, int(raw_id))
        except (TypeError, ValueError):
            career = None
    elif payload.get("slug"):
        career = Career.query.filter_by(slug=payload["slug"], is_active=True).first()
    if career is None or not career.is_active:
        raise ApiError("An active career_id or slug is required.", 400, "validation_error")
    return career


def _owned_roadmap(profile, roadmap_id: int) -> LearningRoadmap:
    roadmap = db.session.get(LearningRoadmap, roadmap_id)
    if roadmap is None or roadmap.student_profile_id != profile.id:
        raise ApiError("Roadmap not found.", 404, "not_found")
    return roadmap


@bp.post("/generate")
@login_required
@roles_required("student")
def generate():
    profile = get_or_create_profile(current_user)
    payload = request.get_json(silent=True) or {}
    career = _career_from_payload(payload)
    roadmap, created = generate_roadmap(profile, career)
    return jsonify(
        {
            "message": "Roadmap created." if created else "Existing roadmap returned; progress preserved.",
            "created": created,
            "roadmap": roadmap.to_dict(),
        }
    )


@bp.get("")
@login_required
@roles_required("student")
def list_roadmaps():
    profile = get_or_create_profile(current_user)
    roadmaps = (
        LearningRoadmap.query.filter_by(student_profile_id=profile.id)
        .order_by(LearningRoadmap.created_at.desc())
        .all()
    )
    return jsonify({"roadmaps": [roadmap.to_dict() for roadmap in roadmaps]})


@bp.get("/<int:roadmap_id>")
@login_required
@roles_required("student")
def get_roadmap(roadmap_id: int):
    profile = get_or_create_profile(current_user)
    roadmap = _owned_roadmap(profile, roadmap_id)
    return jsonify({"roadmap": roadmap.to_dict()})


@bp.patch("/<int:roadmap_id>")
@login_required
@roles_required("student")
def update_roadmap(roadmap_id: int):
    profile = get_or_create_profile(current_user)
    roadmap = _owned_roadmap(profile, roadmap_id)
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    if status not in {"active", "paused", "completed", "archived"}:
        raise ApiError("Invalid roadmap status.", 400, "validation_error")
    roadmap.status = status
    db.session.commit()
    return jsonify({"message": "Roadmap updated.", "roadmap": roadmap.to_dict()})


@bp.patch("/<int:roadmap_id>/tasks/<int:task_id>")
@login_required
@roles_required("student")
def update_task(roadmap_id: int, task_id: int):
    profile = get_or_create_profile(current_user)
    roadmap = _owned_roadmap(profile, roadmap_id)
    payload = request.get_json(silent=True) or {}
    task = update_task_status(roadmap, task_id, payload.get("status"))
    return jsonify(
        {
            "message": "Task status updated.",
            "task": task.to_dict(),
            "progress_percent": roadmap.progress_percent,
        }
    )
