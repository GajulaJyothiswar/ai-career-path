"""Student school participation and counsellor-access consent workflows."""

from __future__ import annotations

from flask import current_app

from app.extensions import db
from app.models import (
    Institution,
    InstitutionMembership,
    StudentCounsellorAssignment,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.utils.errors import ApiError
from app.utils.validators import as_bool, clean_text, is_valid_email, normalise_email


def consent_dict(record: StudentSchoolConsent) -> dict:
    return record.to_dict()


def list_consents(user_id: int) -> list[StudentSchoolConsent]:
    return (
        StudentSchoolConsent.query.filter_by(user_id=user_id)
        .order_by(StudentSchoolConsent.created_at.desc(), StudentSchoolConsent.id.desc())
        .all()
    )


def active_consent(user_id: int, institution_id: int) -> StudentSchoolConsent | None:
    from .tenant_service import active_school_consent

    return active_school_consent(user_id, institution_id)


def _validate_consent_payload(payload: dict) -> dict:
    school_participation = as_bool(payload.get("school_participation"), False)
    data_sharing = as_bool(payload.get("data_sharing"), False)
    if not school_participation or not data_sharing:
        raise ApiError(
            "School participation and limited data sharing consent are required.",
            400,
            "consent_required",
        )

    guardian_required = as_bool(payload.get("guardian_required"), False)
    guardian_consent = as_bool(payload.get("guardian_consent"), False)
    guardian_name = clean_text(payload.get("guardian_name"), "guardian_name", 150)
    guardian_relationship = clean_text(
        payload.get("guardian_relationship"), "guardian_relationship", 80
    )
    guardian_email = clean_text(payload.get("guardian_email"), "guardian_email", 255)
    if guardian_email is not None:
        guardian_email = normalise_email(guardian_email)
        if not is_valid_email(guardian_email):
            raise ApiError("Enter a valid guardian email address.", 400, "validation_error")
    if guardian_required and (not guardian_consent or not guardian_name or not guardian_relationship):
        raise ApiError(
            "Guardian consent, name and relationship are required for this student.",
            400,
            "guardian_consent_required",
        )

    return {
        "school_participation": school_participation,
        "data_sharing": data_sharing,
        "counsellor_access": as_bool(payload.get("counsellor_access"), False),
        "guardian_required": guardian_required,
        "guardian_name": guardian_name,
        "guardian_relationship": guardian_relationship,
        "guardian_email": guardian_email,
        "guardian_consent": guardian_consent,
    }


def grant_school_consent(
    user_id: int, institution_id: int, payload: dict, *, commit: bool = True
) -> StudentSchoolConsent:
    """Replace any active consent with a newly granted, auditable record."""
    from app.services.auth_service import log_activity

    values = _validate_consent_payload(payload)
    user = db.session.get(User, user_id)
    institution = db.session.get(Institution, institution_id)
    if user is None or user.role != "student":
        raise ApiError("Student account not found.", 404, "not_found")
    if institution is None or not institution.is_verified:
        raise ApiError("Institution is unavailable.", 400, "validation_error")
    membership = InstitutionMembership.query.filter_by(
        user_id=user_id,
        institution_id=institution_id,
        membership_role="student",
        status="active",
    ).first()
    if membership is None:
        raise ApiError("You are not an active member of this institution.", 403, "forbidden")

    now = utcnow()
    StudentSchoolConsent.query.filter_by(
        user_id=user_id, institution_id=institution_id, withdrawn_at=None
    ).update({"withdrawn_at": now}, synchronize_session=False)
    db.session.flush()

    record = StudentSchoolConsent(
        user_id=user_id,
        institution_id=institution_id,
        granted_at=now,
        guardian_consent_at=now if values["guardian_consent"] else None,
        **values,
    )
    db.session.add(record)
    log_activity(
        user_id,
        "school_consent_granted",
        {
            "institution_id": institution_id,
            "counsellor_access": values["counsellor_access"],
            "guardian_required": values["guardian_required"],
        },
        institution_id=institution_id,
        commit=False,
    )
    db.session.flush()
    if commit:
        db.session.commit()
    return record


def withdraw_school_consent(
    user_id: int, institution_id: int, *, commit: bool = True
) -> StudentSchoolConsent | None:
    """Withdraw consent and immediately revoke school staff access."""
    from app.services.auth_service import log_activity

    records = (
        StudentSchoolConsent.query.filter_by(
            user_id=user_id, institution_id=institution_id, withdrawn_at=None
        ).all()
    )
    if not records:
        return None
    for record in records:
        record.withdraw()
    from app.models import StudentProfile

    profile = StudentProfile.query.filter_by(user_id=user_id).first()
    if profile is not None:
        StudentCounsellorAssignment.query.filter(
            StudentCounsellorAssignment.institution_id == institution_id,
            StudentCounsellorAssignment.student_profile_id == profile.id,
            StudentCounsellorAssignment.is_active.is_(True),
        ).update({"is_active": False}, synchronize_session=False)
    log_activity(
        user_id,
        "school_consent_withdrawn",
        {"institution_id": institution_id},
        institution_id=institution_id,
        commit=False,
    )
    db.session.flush()
    if commit:
        db.session.commit()
    current_app.logger.info(
        "Withdrew school consent for user %s at institution %s", user_id, institution_id
    )
    return records[0]
