"""Single-use, expiring school invitations and onboarding helpers."""

from __future__ import annotations

import secrets
import string
from datetime import timedelta

from flask import current_app
from sqlalchemy import text

from app.extensions import db
from app.models import (
    CounsellorProfile,
    Institution,
    InstitutionInvitation,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.utils.errors import ApiError
from app.utils.validators import is_valid_email, normalise_email

from .auth_service import log_activity, token_digest

_CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_code(role: str) -> str:
    prefix = "S" if role == "student" else "C"
    body = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(10))
    return f"PF-{prefix}-{body}"


def create_invitation(
    institution_id: int, email: str, role: str, created_by_id: int
) -> tuple[InstitutionInvitation, str]:
    email = normalise_email(email)
    if not is_valid_email(email):
        raise ApiError("Enter a valid email address.", 400, "validation_error")
    if role not in {"student", "counsellor"}:
        raise ApiError("Unsupported invitation role.", 400, "validation_error")

    institution = db.session.get(Institution, institution_id)
    if institution is None or not institution.is_verified:
        raise ApiError("Institution is unavailable.", 400, "validation_error")

    now = utcnow()
    InstitutionInvitation.query.filter_by(
        institution_id=institution_id,
        email=email,
        membership_role=role,
        consumed_at=None,
        revoked_at=None,
    ).update({"revoked_at": now}, synchronize_session=False)

    code = generate_code(role)
    record = InstitutionInvitation(
        institution_id=institution_id,
        email=email,
        membership_role=role,
        code_hash=token_digest(code),
        expires_at=now + timedelta(hours=int(current_app.config["INVITATION_EXPIRY_HOURS"])),
        created_by_id=created_by_id,
    )
    db.session.add(record)
    log_activity(
        created_by_id,
        "invitation_created",
        {"institution_id": institution_id, "email": email, "membership_role": role},
        institution_id=institution_id,
        commit=False,
    )
    db.session.flush()
    db.session.commit()
    return record, code


def _set_invitation_context(code: str) -> InstitutionInvitation | None:
    """Resolve a code through a definer helper and bind its tenant for RLS."""
    if not isinstance(code, str) or not 8 <= len(code.strip()) <= 80:
        return None
    code = code.strip()
    if db.session.get_bind().dialect.name != "postgresql":
        return InstitutionInvitation.query.filter_by(code_hash=token_digest(code)).first()

    row = db.session.execute(
        text("SELECT invitation_id, institution_id FROM app_invitation_context(:code)"),
        {"code": code},
    ).first()
    if row is None:
        return None
    db.session.execute(
        text("SELECT set_config('app.current_invitation_id', :value, true)"),
        {"value": str(row.invitation_id)},
    )
    db.session.execute(
        text("SELECT set_config('app.current_tenant_id', :value, true)"),
        {"value": str(row.institution_id)},
    )
    return db.session.get(InstitutionInvitation, row.invitation_id)


def find_invitation(code: str) -> InstitutionInvitation | None:
    return _set_invitation_context(code)


def require_invitation(code: str, email: str | None = None) -> InstitutionInvitation:
    invitation = find_invitation(code)
    if invitation is None or not invitation.is_usable(email):
        raise ApiError("This invitation is invalid, expired or already used.", 400, "invalid_invitation")
    return invitation


def preview(code: str) -> dict:
    invitation = require_invitation(code)
    email = invitation.email
    masked = email[:2] + "***" + email[email.find("@"):] if "@" in email else "***"
    return {
        "institution_name": invitation.institution.name if invitation.institution else None,
        "membership_role": invitation.membership_role,
        "email_hint": masked,
        "expires_at": invitation.expires_at.isoformat() if invitation.expires_at else None,
        "status": invitation.status,
    }


def _consume(invitation: InstitutionInvitation, user: User) -> None:
    """Mark an invitation consumed; the caller owns the final commit."""
    invitation.consumed_at = utcnow()
    invitation.accepted_by_id = user.id
    log_activity(
        user.id,
        "invitation_accepted",
        {
            "invitation_id": invitation.id,
            "institution_id": invitation.institution_id,
            "membership_role": invitation.membership_role,
        },
        institution_id=invitation.institution_id,
        commit=False,
    )
    db.session.flush()


def accept_existing_user(
    invitation: InstitutionInvitation,
    user: User,
    consent_payload: dict | None = None,
) -> None:
    """Accept an invitation using an existing verified account."""
    if user.email.strip().lower() != invitation.email.strip().lower():
        raise ApiError(
            "This invitation was issued for a different email address.", 403, "forbidden"
        )
    if not user.is_active or not user.is_email_verified:
        raise ApiError("Verify and activate your account before joining a school.", 403, "forbidden")

    if invitation.membership_role == "student":
        if user.role != "student":
            raise ApiError("This invitation is for a student account.", 403, "forbidden")
        from .consent_service import grant_school_consent
        from .tenant_service import join_school

        join_school(
            user.id,
            invitation.institution_id,
            action="student_joined_by_invitation",
            commit=False,
        )
        grant_school_consent(
            user.id, invitation.institution_id, consent_payload or {}, commit=False
        )
    else:
        if user.role != "counsellor":
            raise ApiError("This invitation is for a counsellor account.", 403, "forbidden")
        from app.models import InstitutionMembership

        existing = InstitutionMembership.query.filter_by(
            user_id=user.id,
            institution_id=invitation.institution_id,
            membership_role="counsellor",
        ).first()
        if existing is None:
            db.session.add(
                InstitutionMembership(
                    user_id=user.id,
                    institution_id=invitation.institution_id,
                    membership_role="counsellor",
                    status="active",
                )
            )
        else:
            existing.status = "active"
            existing.deactivated_at = None
        if user.counsellor_profile is None:
            user.counsellor_profile = CounsellorProfile(is_active=True)
        elif not user.counsellor_profile.is_active:
            user.counsellor_profile.is_active = True
        db.session.flush()
        log_activity(
            user.id,
            "counsellor_joined_by_invitation",
            {"institution_id": invitation.institution_id},
            institution_id=invitation.institution_id,
            commit=False,
        )
    _consume(invitation, user)
    db.session.commit()


def register_invited_student(
    invitation: InstitutionInvitation,
    payload: dict,
) -> tuple[User, InstitutionInvitation]:
    """Create a student account, membership and consent from a student invite."""
    from app.utils.validators import validate_password

    if invitation.membership_role != "student":
        raise ApiError("This invitation is not for student registration.", 403, "forbidden")
    if User.query.filter_by(email=invitation.email).first() is not None:
        raise ApiError("An account with this email already exists.", 409, "email_exists")
    if payload.get("password") != payload.get("confirm_password"):
        raise ApiError("Passwords do not match.", 400, "validation_error")
    valid, message = validate_password(payload.get("password"))
    if not valid:
        raise ApiError(message, 400, "weak_password")

    user = User(
        full_name=payload["full_name"].strip(),
        email=invitation.email,
        role="student",
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(payload["password"])
    user.student_profile = StudentProfile(user=user)
    db.session.add(user)
    db.session.flush()

    # The accepted invitation authorises creation of the student's own
    # membership and consent rows on PostgreSQL under RLS.
    if db.session.get_bind().dialect.name == "postgresql":
        db.session.execute(
            text("SELECT set_config('app.current_user_id', :value, true)"),
            {"value": str(user.id)},
        )
        db.session.execute(text("SELECT set_config('app.is_authenticated', 'true', true)"))

    from .consent_service import grant_school_consent
    from .tenant_service import join_school

    join_school(
        user.id,
        invitation.institution_id,
        action="student_registered_by_invitation",
        commit=False,
    )
    grant_school_consent(user.id, invitation.institution_id, payload, commit=False)
    log_activity(user.id, "register_by_invitation", {"role": "student"}, commit=False)
    _consume(invitation, user)
    db.session.commit()
    return user, invitation
