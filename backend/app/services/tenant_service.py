"""Tenant membership, authorization and student portability services."""

from __future__ import annotations

from flask import current_app, session
from flask_login import current_user

from app.extensions import db
from app.models import (
    Institution,
    InstitutionMembership,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.utils.errors import ApiError

from .tenant_context import refresh_request_settings


def active_memberships(user_id: int | None = None):
    if user_id is None:
        if not current_user.is_authenticated:
            return []
        user_id = current_user.id
    return InstitutionMembership.query.filter_by(
        user_id=user_id, status="active"
    ).all()


def current_membership() -> InstitutionMembership | None:
    if not current_user.is_authenticated:
        return None
    active_id = session.get("active_institution_id")
    if active_id is None:
        return None
    try:
        active_id = int(active_id)
    except (TypeError, ValueError):
        return None
    for membership in active_memberships(current_user.id):
        if membership.institution_id == active_id:
            if not membership.institution.is_verified:
                return None
            return membership
    return None


def require_membership(*roles: str) -> InstitutionMembership:
    membership = current_membership()
    if not current_user.is_active:
        raise ApiError("This account is inactive.", 403, "forbidden")
    if membership is None:
        raise ApiError(
            "An active institution membership is required for this action.",
            403,
            "tenant_required",
        )
    if roles and membership.membership_role not in roles:
        raise ApiError(
            "Your institution role does not permit this action.",
            403,
            "forbidden",
        )
    return membership


def require_tenant() -> int:
    membership = require_membership()
    return membership.institution_id


def list_selectable_institutions() -> list[Institution]:
    memberships = active_memberships(current_user.id if current_user.is_authenticated else -1)
    ids = [membership.institution_id for membership in memberships]
    if not ids:
        return []
    return (
        Institution.query.filter(
            Institution.id.in_(ids),
            Institution.is_active.is_(True),
            Institution.verification_status == "verified",
        )
        .order_by(Institution.name)
        .all()
    )


def set_active_institution(institution_id) -> InstitutionMembership:
    try:
        institution_id = int(institution_id)
    except (TypeError, ValueError):
        raise ApiError("Invalid institution identifier.", 400, "validation_error")

    membership = next(
        (
            item
            for item in active_memberships(current_user.id)
            if item.institution_id == institution_id
        ),
        None,
    )
    institution = db.session.get(Institution, institution_id)
    if membership is None or institution is None or not institution.is_verified:
        raise ApiError(
            "You do not have an active membership for that institution.",
            403,
            "forbidden",
        )
    session["active_institution_id"] = institution_id
    refresh_request_settings()
    return membership


def clear_active_institution() -> None:
    session.pop("active_institution_id", None)
    refresh_request_settings()


def auto_select_for_user(user: User) -> None:
    """Select a single unambiguous membership at login."""
    memberships = [
        item
        for item in active_memberships(user.id)
        if item.institution is not None and item.institution.is_verified
    ]
    students = [item for item in memberships if item.membership_role == "student"]
    if len(students) == 1:
        session["active_institution_id"] = students[0].institution_id
        refresh_request_settings()
        return
    if user.role in {"admin", "counsellor"}:
        staff = [
            item
            for item in memberships
            if item.membership_role in {"counsellor", "institution_admin"}
        ]
        if len(staff) == 1:
            session["active_institution_id"] = staff[0].institution_id
            refresh_request_settings()
            return
    session.pop("active_institution_id", None)
    refresh_request_settings()


def invalidate_user_sessions(user: User) -> None:
    user.session_version += 1


def _student_membership(user_id: int, institution_id: int) -> InstitutionMembership | None:
    return next(
        (
            item
            for item in active_memberships(user_id)
            if item.institution_id == institution_id
            and item.membership_role == "student"
        ),
        None,
    )


def _any_student_membership(user_id: int, institution_id: int) -> InstitutionMembership | None:
    return next(
        (
            item
            for item in InstitutionMembership.query.filter_by(
                user_id=user_id, institution_id=institution_id, membership_role="student"
            )
        ),
        None,
    )


def active_school_consent(
    user_id: int, institution_id: int
) -> StudentSchoolConsent | None:
    """Return the latest active participation consent for a student/school."""
    records = (
        StudentSchoolConsent.query.filter_by(
            user_id=user_id, institution_id=institution_id
        )
        .order_by(StudentSchoolConsent.created_at.desc(), StudentSchoolConsent.id.desc())
        .all()
    )
    return next((record for record in records if record.is_active), None)


def can_access_student_profile(profile_id: int) -> bool:
    profile = db.session.get(StudentProfile, profile_id)
    if profile is None:
        return False
    if current_user.is_authenticated and profile.user_id == current_user.id:
        return True

    membership = current_membership()
    if membership is None:
        return False
    if _student_membership(profile.user_id, membership.institution_id) is None:
        return False
    student_user = db.session.get(User, profile.user_id)
    if student_user is None or not student_user.consent_data_collection:
        return False

    consent = active_school_consent(profile.user_id, membership.institution_id)
    if consent is None:
        return False

    if membership.membership_role == "institution_admin":
        return True

    if membership.membership_role == "counsellor":
        if not consent.allows_counsellor():
            return False
        counsellor_profile = current_user.counsellor_profile
        if counsellor_profile is None or not counsellor_profile.is_active:
            return False
        assignment = StudentCounsellorAssignment.query.filter_by(
            student_profile_id=profile_id,
            counsellor_profile_id=counsellor_profile.id,
            institution_id=membership.institution_id,
            is_active=True,
        ).first()
        return assignment is not None

    return False


def require_student_access(profile_id: int) -> StudentProfile:
    profile = db.session.get(StudentProfile, profile_id)
    if profile is None:
        raise ApiError("Student profile not found.", 404, "not_found")
    if not can_access_student_profile(profile_id):
        current_app.logger.warning(
            "Denied student profile %s for user %s", profile_id, getattr(current_user, "id", None)
        )
        raise ApiError("You do not have permission to access this student.", 403, "forbidden")
    return profile


def join_school(
    student_user_id: int,
    target_institution_id: int,
    *,
    action: str = "student_transferred",
    commit: bool = True,
) -> InstitutionMembership:
    """Join a verified school, revoking any prior school access.

    Student-owned profile, recommendations, roadmaps and progress are never
    deleted. Only memberships, assignments and sessions are changed.
    """
    from app.services.auth_service import log_activity

    student = db.session.get(User, student_user_id)
    target = db.session.get(Institution, target_institution_id)
    if student is None or student.role != "student":
        raise ApiError("Student account not found.", 404, "not_found")
    if target is None or not target.is_verified:
        raise ApiError("Target institution is unavailable.", 400, "validation_error")

    previous = [
        item
        for item in active_memberships(student.id)
        if item.membership_role == "student" and item.institution_id != target.id
    ]
    if not previous and any(
        item.institution_id == target.id for item in active_memberships(student.id)
    ):
        return next(
            item
            for item in active_memberships(student.id)
            if item.institution_id == target.id and item.membership_role == "student"
        )

    previous_institution_ids = [item.institution_id for item in previous]
    for membership in previous:
        membership.deactivate()

    membership = _any_student_membership(student.id, target.id)
    if membership is None:
        membership = InstitutionMembership(
            user_id=student.id,
            institution_id=target.id,
            membership_role="student",
            status="active",
        )
        db.session.add(membership)
    else:
        membership.status = "active"
        membership.deactivated_at = None

    if student.student_profile is not None and previous_institution_ids:
        StudentCounsellorAssignment.query.filter(
            StudentCounsellorAssignment.student_profile_id == student.student_profile.id,
            StudentCounsellorAssignment.institution_id.in_(previous_institution_ids),
        ).update({"is_active": False}, synchronize_session=False)

    invalidate_user_sessions(student)
    log_activity(
        current_user.id if current_user.is_authenticated else student.id,
        action,
        {"student_user_id": student.id, "institution_id": target.id},
        institution_id=target.id,
        commit=False,
    )
    db.session.flush()
    if commit:
        db.session.commit()
    return membership


def transfer_student(student_user_id: int, target_institution_id: int) -> InstitutionMembership:
    """Move a student to another institution while preserving all owned data."""
    return join_school(student_user_id, target_institution_id, action="student_transferred")


def leave_school(student_user_id: int | None = None) -> None:
    """Deactivate a student's school membership without deleting account data."""
    from app.services.auth_service import log_activity

    if student_user_id is None:
        if not current_user.is_authenticated:
            raise ApiError("Authentication is required.", 401, "unauthorized")
        student_user_id = current_user.id

    memberships = [
        item
        for item in active_memberships(student_user_id)
        if item.membership_role == "student"
    ]
    if not memberships:
        return

    institution_id = memberships[0].institution_id
    for membership in memberships:
        membership.deactivate()

    student = db.session.get(User, student_user_id)
    if student is not None and student.student_profile is not None:
        StudentCounsellorAssignment.query.filter(
            StudentCounsellorAssignment.student_profile_id == student.student_profile.id,
            StudentCounsellorAssignment.institution_id == institution_id,
        ).update({"is_active": False}, synchronize_session=False)
    if student is not None:
        invalidate_user_sessions(student)

    if current_user.is_authenticated and current_user.id == student_user_id:
        clear_active_institution()

    log_activity(
        current_user.id if current_user.is_authenticated else student_user_id,
        "student_left_school",
        {"student_user_id": student_user_id, "institution_id": institution_id},
        institution_id=institution_id,
    )
    db.session.commit()
