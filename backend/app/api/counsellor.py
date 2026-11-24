"""Assignment-gated counsellor endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import delete, update

from app.extensions import db
from app.models import (
    GuidanceNote,
    LearningRoadmap,
    RoadmapTask,
    StudentCounsellorAssignment,
    StudentProfile,
)
from app.models.base import utcnow
from app.services.auth_service import log_activity
from app.services.tenant_service import can_access_student_profile, require_membership
from app.utils.errors import ApiError
from app.utils.validators import clean_text
from .decorators import membership_required, roles_required

bp = Blueprint("counsellor", __name__, url_prefix="/counsellor")


def _tenant_id() -> int:
    return require_membership("counsellor").institution_id


def _current_counsellor():
    _tenant_id()
    profile = current_user.counsellor_profile
    if profile is None or not profile.is_active:
        raise ApiError("Counsellor profile is unavailable.", 403, "forbidden")
    return profile


def _visible_assignments(counsellor):
    assignments = StudentCounsellorAssignment.query.filter_by(
        counsellor_profile_id=counsellor.id,
        institution_id=_tenant_id(),
        is_active=True,
    ).all()
    return [item for item in assignments if can_access_student_profile(item.student_profile_id)]


def _assigned_student(counsellor, profile_id: int) -> StudentProfile:
    assignment = StudentCounsellorAssignment.query.filter_by(
        counsellor_profile_id=counsellor.id,
        student_profile_id=profile_id,
        institution_id=_tenant_id(),
        is_active=True,
    ).first()
    if assignment is None or not can_access_student_profile(profile_id):
        raise ApiError("Student is not assigned to you.", 404, "not_found")
    return assignment.student


def _owned_note(counsellor, note_id: int) -> GuidanceNote:
    note = db.session.get(GuidanceNote, note_id)
    if note is None or note.counsellor_profile_id != counsellor.id:
        raise ApiError("Note not found.", 404, "not_found")
    # Ownership alone is not enough: the assignment may have been revoked after
    # the note was created. Access must follow the current active assignment.
    _assigned_student(counsellor, note.student_profile_id)
    return note


def _expected_version(payload: dict | None = None) -> int | None:
    """Accept a version precondition from JSON, query string or If-Match."""
    raw = None
    if payload and "expected_version" in payload:
        raw = payload.get("expected_version")
    if raw is None:
        raw = request.args.get("expected_version")
    if raw is None:
        raw = request.headers.get("If-Match")
    if raw in (None, ""):
        return None
    if isinstance(raw, str):
        raw = raw.strip().strip('"')
    try:
        version = int(raw)
    except (TypeError, ValueError):
        raise ApiError("expected_version must be a whole number.", 400, "validation_error")
    if version < 0:
        raise ApiError("expected_version cannot be negative.", 400, "validation_error")
    return version


def _version_conflict() -> ApiError:
    return ApiError(
        "This note changed since you opened it. Review the latest version and try again.",
        409,
        "note_version_conflict",
    )


def _student_card(profile: StudentProfile) -> dict:
    roadmaps = profile.roadmaps
    return {
        "id": profile.id,
        "full_name": profile.user.full_name if profile.user else None,
        "email": profile.user.email if profile.user else None,
        "state": profile.state,
        "tenth_percentage": float(profile.tenth_percentage) if profile.tenth_percentage else None,
        "profile_completion": profile.completion_percent(),
        "onboarding_completed": profile.onboarding_completed,
        "recommendation_count": len(profile.recommendations),
        "skill_gap_count": len(profile.skill_gap_reports),
        "roadmap_progress": [{"career": roadmap.career.name if roadmap.career else None, "progress": roadmap.progress_percent} for roadmap in roadmaps],
        "note_count": len(profile.guidance_notes),
    }


@bp.get("/overview")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def overview():
    counsellor = _current_counsellor()
    assignments = [item.student for item in _visible_assignments(counsellor) if item.student]
    roadmaps = LearningRoadmap.query.filter(
        LearningRoadmap.student_profile_id.in_([item.id for item in assignments])
    ).all() if assignments else []
    visible_ids = [item.id for item in assignments]
    notes = (
        GuidanceNote.query.filter(
            GuidanceNote.counsellor_profile_id == counsellor.id,
            GuidanceNote.student_profile_id.in_(visible_ids),
        ).count()
        if visible_ids
        else 0
    )
    return jsonify(
        {
            "overview": {
                "assigned_students": len(assignments),
                "completed_onboarding": sum(1 for item in assignments if item.onboarding_completed),
                "active_roadmaps": sum(1 for item in roadmaps if item.status == "active"),
                "average_roadmap_progress": (
                    round(sum(item.progress_percent for item in roadmaps) / len(roadmaps)) if roadmaps else 0
                ),
                "guidance_notes": notes,
            },
            "students": [_student_card(item) for item in assignments],
        }
    )


@bp.get("/students")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def list_students():
    counsellor = _current_counsellor()
    assignments = [item.student for item in _visible_assignments(counsellor) if item.student]
    return jsonify({"students": [_student_card(item) for item in assignments]})


@bp.get("/students/<int:profile_id>")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def student_detail(profile_id: int):
    counsellor = _current_counsellor()
    profile = _assigned_student(counsellor, profile_id)
    return jsonify(
        {
            "student": _student_card(profile),
            "profile": profile.to_dict(include_user=True),
            "recommendations": [item.to_dict() for item in profile.recommendations],
            "skill_gap_reports": [item.to_dict() for item in profile.skill_gap_reports],
            "roadmaps": [item.to_dict() for item in profile.roadmaps],
            "guidance_notes": [
                item.to_dict() for item in sorted(profile.guidance_notes, key=lambda note: note.created_at or note.id, reverse=True)
            ],
        }
    )


@bp.post("/students/<int:profile_id>/notes")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def add_note(profile_id: int):
    counsellor = _current_counsellor()
    profile = _assigned_student(counsellor, profile_id)
    payload = request.get_json(silent=True) or {}
    note = clean_text(payload.get("note"), "note", 3000, required=True)
    roadmap_id = payload.get("roadmap_id")
    roadmap = None
    if roadmap_id not in (None, ""):
        try:
            roadmap_id = int(roadmap_id)
        except (TypeError, ValueError):
            raise ApiError("Invalid roadmap.", 400, "validation_error")
        roadmap = db.session.get(LearningRoadmap, roadmap_id)
        if roadmap is None or roadmap.student_profile_id != profile.id:
            raise ApiError("Roadmap not found for this student.", 404, "not_found")

    entry = GuidanceNote(
        counsellor_profile_id=counsellor.id,
        student_profile_id=profile.id,
        roadmap_id=roadmap.id if roadmap else None,
        note=note,
    )
    db.session.add(entry)
    log_activity(current_user.id, "guidance_note_added", {"student_profile_id": profile.id})
    db.session.commit()
    return jsonify({"message": "Guidance note saved.", "note": entry.to_dict()}), 201


@bp.patch("/notes/<int:note_id>")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def update_note(note_id: int):
    counsellor = _current_counsellor()
    note = _owned_note(counsellor, note_id)
    payload = request.get_json(silent=True) or {}
    text = clean_text(payload.get("note"), "note", 3000, required=True)
    expected_version = _expected_version(payload)

    statement = (
        update(GuidanceNote)
        .where(
            GuidanceNote.id == note.id,
            GuidanceNote.counsellor_profile_id == counsellor.id,
        )
        .values(
            note=text,
            version=GuidanceNote.version + 1,
            updated_at=utcnow(),
        )
    )
    if expected_version is not None:
        statement = statement.where(GuidanceNote.version == expected_version)
    result = db.session.execute(statement, execution_options={"synchronize_session": False})
    if result.rowcount != 1:
        raise _version_conflict()

    log_activity(current_user.id, "guidance_note_updated", {"note_id": note.id})
    db.session.refresh(note)
    return jsonify({"message": "Note updated.", "note": note.to_dict()})


@bp.delete("/notes/<int:note_id>")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def delete_note(note_id: int):
    counsellor = _current_counsellor()
    note = _owned_note(counsellor, note_id)
    expected_version = _expected_version(request.get_json(silent=True))

    statement = delete(GuidanceNote).where(
        GuidanceNote.id == note.id,
        GuidanceNote.counsellor_profile_id == counsellor.id,
    )
    if expected_version is not None:
        statement = statement.where(GuidanceNote.version == expected_version)
    result = db.session.execute(statement, execution_options={"synchronize_session": False})
    if result.rowcount != 1:
        raise _version_conflict()

    log_activity(current_user.id, "guidance_note_deleted", {"note_id": note.id})
    return jsonify({"message": "Note deleted."})


def _owned_roadmap(counsellor, roadmap_id: int) -> LearningRoadmap:
    roadmap = db.session.get(LearningRoadmap, roadmap_id)
    if roadmap is None:
        raise ApiError("Roadmap not found.", 404, "not_found")
    _assigned_student(counsellor, roadmap.student_profile_id)
    if roadmap.counsellor_profile_id is None:
        roadmap.counsellor_profile_id = counsellor.id
    return roadmap


@bp.patch("/roadmaps/<int:roadmap_id>")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def review_roadmap(roadmap_id: int):
    counsellor = _current_counsellor()
    roadmap = _owned_roadmap(counsellor, roadmap_id)
    payload = request.get_json(silent=True) or {}
    if "review_note" in payload:
        roadmap.review_note = (payload.get("review_note") or "")[:2000] or None
    if "status" in payload:
        if payload["status"] not in {"active", "paused", "completed", "archived"}:
            raise ApiError("Invalid roadmap status.", 400, "validation_error")
        roadmap.status = payload["status"]
    log_activity(current_user.id, "roadmap_reviewed", {"roadmap_id": roadmap.id})
    db.session.commit()
    return jsonify({"message": "Roadmap review saved.", "roadmap": roadmap.to_dict()})


@bp.patch("/roadmaps/<int:roadmap_id>/tasks/<int:task_id>")
@login_required
@roles_required("counsellor")
@membership_required("counsellor")
def review_task(roadmap_id: int, task_id: int):
    counsellor = _current_counsellor()
    roadmap = _owned_roadmap(counsellor, roadmap_id)
    task = db.session.get(RoadmapTask, task_id)
    if task is None or task.roadmap_id != roadmap.id:
        raise ApiError("Task not found.", 404, "not_found")
    payload = request.get_json(silent=True) or {}
    task.counsellor_notes = (payload.get("counsellor_notes") or "")[:1000] or None
    db.session.commit()
    return jsonify({"message": "Task note saved.", "task": task.to_dict()})
