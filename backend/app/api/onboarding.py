"""Phase 4 school onboarding, consent and privacy-request endpoints."""

from __future__ import annotations

import re

from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_required, login_user

from app.extensions import db
from app.models import (
    VALID_INVITATION_ROLES,
    VALID_PRIVACY_REQUEST_TYPES,
    VALID_VERIFICATION_STATUSES,
    ActivityLog,
    Institution,
    InstitutionInvitation,
    InstitutionMembership,
    PrivacyRequest,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.services.auth_service import find_user_by_email, log_activity
from app.services.consent_service import (
    grant_school_consent,
    list_consents,
    withdraw_school_consent,
)
from app.services.invitation_service import (
    accept_existing_user,
    create_invitation,
    find_invitation,
    preview,
    register_invited_student,
    require_invitation,
)
from app.services.rate_limit_service import client_ip, enforce_named_limit
from app.services.tenant_service import (
    active_memberships,
    clear_active_institution,
    require_tenant,
)
from app.utils.csrf import rotate_csrf_token
from app.utils.errors import ApiError
from app.utils.validators import (
    as_bool,
    clean_text,
    is_valid_email,
    is_valid_name,
    normalise_email,
    require_fields,
    validate_choice,
    validated_email,
)
from .decorators import membership_required, roles_required


admin_bp = Blueprint("admin_onboarding", __name__, url_prefix="/admin")
me_bp = Blueprint("me_onboarding", __name__, url_prefix="/me")
invitations_bp = Blueprint("invitations", __name__, url_prefix="/invitations")

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,50}$")


def _page_args() -> tuple[int, int]:
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", 20, type=int)))
    return page, per_page


def _institution_or_404(institution_id: int) -> Institution:
    institution = db.session.get(Institution, institution_id)
    if institution is None:
        raise ApiError("Institution not found.", 404, "not_found")
    return institution


def _membership_dict(membership: InstitutionMembership) -> dict:
    user = db.session.get(User, membership.user_id)
    data = {
        "id": membership.id,
        "user_id": membership.user_id,
        "membership_role": membership.membership_role,
        "status": membership.status,
        "deactivated_at": membership.deactivated_at.isoformat() if membership.deactivated_at else None,
    }
    if user is not None:
        data["full_name"] = user.full_name
        data["email"] = user.email
        data["is_active"] = user.is_active
    if membership.membership_role == "student":
        from app.services.tenant_service import active_school_consent

        consent = active_school_consent(membership.user_id, membership.institution_id)
        data["school_consent"] = consent.to_dict() if consent else None
    return data


# ---------------------------------------------------------------------------
# Global admin institution registration and verification
# ---------------------------------------------------------------------------


@admin_bp.post("/institutions")
@login_required
@roles_required("admin")
def register_institution():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "name", "code", "contact_email")
    name = clean_text(payload["name"], "name", 200, required=True)
    code = clean_text(payload["code"], "code", 50, required=True)
    if not CODE_RE.fullmatch(code):
        raise ApiError(
            "code must contain 3-50 letters, numbers, hyphens or underscores.",
            400,
            "validation_error",
        )
    if Institution.query.filter_by(code=code).first() is not None:
        raise ApiError("An institution with this code already exists.", 409, "institution_exists")

    contact_email = validated_email(payload["contact_email"])
    institution = Institution(
        name=name,
        code=code,
        institution_type=clean_text(payload.get("institution_type"), "institution_type", 50)
        or "school",
        is_active=True,
        verification_status="pending",
        registered_by_id=current_user.id,
        contact_email=contact_email,
        contact_phone=clean_text(payload.get("contact_phone"), "contact_phone", 50),
        address=clean_text(payload.get("address"), "address", 2000),
        website=clean_text(payload.get("website"), "website", 500),
        state=clean_text(payload.get("state"), "state", 120),
        district=clean_text(payload.get("district"), "district", 120),
    )
    db.session.add(institution)
    db.session.flush()
    log_activity(
        current_user.id,
        "institution_registered",
        {"institution_id": institution.id, "code": code},
        institution_id=institution.id,
        commit=False,
    )
    db.session.commit()
    return jsonify({"message": "Institution registered for review.", "institution": institution.to_dict()}), 201


@admin_bp.get("/institutions")
@login_required
@roles_required("admin")
def list_institutions():
    status = request.args.get("verification_status")
    query = Institution.query
    if status:
        status = validate_choice(
            status, VALID_VERIFICATION_STATUSES, "verification_status"
        )
        query = query.filter_by(verification_status=status)
    search = request.args.get("q")
    if search:
        query = query.filter(Institution.name.ilike(f"%{search}%"))
    page, per_page = _page_args()
    pagination = query.order_by(Institution.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        {
            "institutions": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
        }
    )


@admin_bp.get("/institutions/<int:institution_id>")
@login_required
@roles_required("admin")
def institution_detail(institution_id: int):
    institution = _institution_or_404(institution_id)
    memberships = InstitutionMembership.query.filter_by(
        institution_id=institution.id
    ).all()
    return jsonify(
        {
            "institution": institution.to_dict(),
            "member_count": len(memberships),
            "admin_count": sum(
                1 for item in memberships if item.membership_role == "institution_admin"
            ),
        }
    )


@admin_bp.patch("/institutions/<int:institution_id>/verification")
@login_required
@roles_required("admin")
def review_institution(institution_id: int):
    payload = request.get_json(silent=True) or {}
    status = validate_choice(
        payload.get("verification_status"),
        VALID_VERIFICATION_STATUSES,
        "verification_status",
    )
    if status is None:
        raise ApiError("verification_status is required.", 400, "validation_error")
    institution = _institution_or_404(institution_id)
    institution.verification_status = status
    institution.verification_notes = clean_text(
        payload.get("verification_notes"), "verification_notes", 2000
    )
    institution.verified_by_id = current_user.id
    institution.verified_at = utcnow() if status == "verified" else None
    if status != "verified":
        # An unusable institution must never remain the active tenant.
        from app.services.tenant_service import clear_active_institution

        for user_id in [
            membership.user_id
            for membership in InstitutionMembership.query.filter_by(
                institution_id=institution.id, status="active"
            ).all()
        ]:
            user = db.session.get(User, user_id)
            if user is not None:
                user.session_version += 1
        if current_membership_institution() == institution.id:
            clear_active_institution()
    log_activity(
        current_user.id,
        "institution_verification_changed",
        {"institution_id": institution.id, "verification_status": status},
        institution_id=institution.id,
        commit=False,
    )
    db.session.commit()
    return jsonify(
        {"message": "Institution verification updated.", "institution": institution.to_dict()}
    )


def current_membership_institution() -> int | None:
    from app.services.tenant_service import current_membership

    membership = current_membership()
    return membership.institution_id if membership else None


@admin_bp.post("/institutions/<int:institution_id>/admins")
@login_required
@roles_required("admin")
def add_institution_admin(institution_id: int):
    """Grant an existing platform admin an institution_admin membership.

    Invitations never carry the institution_admin role; this explicit,
    audited global-admin action is the only way to create school admins.
    """
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "email")
    institution = _institution_or_404(institution_id)
    email = validated_email(payload["email"])
    user = find_user_by_email(email)
    if user is None or user.role != "admin" or not user.is_active:
        raise ApiError("An active platform admin account was not found.", 404, "not_found")
    existing = InstitutionMembership.query.filter_by(
        user_id=user.id,
        institution_id=institution.id,
        membership_role="institution_admin",
    ).first()
    if existing is None:
        existing = InstitutionMembership(
            user_id=user.id,
            institution_id=institution.id,
            membership_role="institution_admin",
            status="active",
        )
        db.session.add(existing)
    else:
        existing.status = "active"
        existing.deactivated_at = None
    log_activity(
        current_user.id,
        "institution_admin_granted",
        {"institution_id": institution.id, "user_id": user.id},
        institution_id=institution.id,
        commit=False,
    )
    db.session.commit()
    return jsonify({"message": "Institution administrator granted.", "membership": _membership_dict(existing)}), 201


# ---------------------------------------------------------------------------
# Institution administrator endpoints (global admin + active school membership)
# ---------------------------------------------------------------------------


@admin_bp.get("/institution/profile")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def institution_profile():
    institution = _institution_or_404(require_tenant())
    return jsonify({"institution": institution.to_dict()})


@admin_bp.get("/institution/members")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def institution_members():
    institution_id = require_tenant()
    role = request.args.get("membership_role")
    query = InstitutionMembership.query.filter_by(institution_id=institution_id)
    if role:
        role = validate_choice(
            role, ("student", "counsellor", "institution_admin"), "membership_role"
        )
        query = query.filter_by(membership_role=role)
    return jsonify(
        {"members": [_membership_dict(item) for item in query.order_by(InstitutionMembership.id).all()]}
    )


@admin_bp.patch("/institution/members/<int:membership_id>")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def update_institution_member(membership_id: int):
    institution_id = require_tenant()
    membership = db.session.get(InstitutionMembership, membership_id)
    if membership is None or membership.institution_id != institution_id:
        raise ApiError("Membership not found.", 404, "not_found")
    if membership.membership_role != "counsellor":
        raise ApiError(
            "Only counsellor memberships can be managed here. "
            "Use transfer or exit endpoints for students.",
            400,
            "validation_error",
        )
    if membership.user_id == current_user.id:
        raise ApiError("You cannot change your own institution access.", 400, "validation_error")
    payload = request.get_json(silent=True) or {}
    if "status" not in payload:
        raise ApiError("status is required.", 400, "validation_error")
    status = validate_choice(payload["status"], ("active", "inactive"), "status")
    membership.status = status
    membership.deactivated_at = utcnow() if status == "inactive" else None
    user = db.session.get(User, membership.user_id)
    if user is not None:
        user.session_version += 1
        if user.counsellor_profile is not None:
            user.counsellor_profile.is_active = status == "active"
    if status == "inactive":
        StudentCounsellorAssignment.query.filter_by(
            institution_id=institution_id,
            counsellor_profile_id=user.counsellor_profile.id if user and user.counsellor_profile else -1,
        ).update({"is_active": False}, synchronize_session=False)
    log_activity(
        current_user.id,
        "institution_member_status_changed",
        {"membership_id": membership.id, "status": status},
        institution_id=institution_id,
        commit=False,
    )
    db.session.commit()
    return jsonify({"message": "Membership updated.", "member": _membership_dict(membership)})


@admin_bp.get("/institution/summary")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def institution_summary():
    institution_id = require_tenant()
    students = User.query.join(
        InstitutionMembership, InstitutionMembership.user_id == User.id
    ).filter(
        User.role == "student",
        InstitutionMembership.institution_id == institution_id,
        InstitutionMembership.membership_role == "student",
        InstitutionMembership.status == "active",
    ).all()
    consented = sum(
        1
        for student in students
        if StudentSchoolConsent.query.filter_by(
            user_id=student.id, institution_id=institution_id, withdrawn_at=None
        ).filter(
            StudentSchoolConsent.school_participation.is_(True),
            StudentSchoolConsent.data_sharing.is_(True),
        ).first()
        is not None
    )
    return jsonify(
        {
            "summary": {
                "students": len(students),
                "students_with_consent": consented,
                "students_without_consent": len(students) - consented,
                "counsellors": InstitutionMembership.query.filter_by(
                    institution_id=institution_id,
                    membership_role="counsellor",
                    status="active",
                ).count(),
                "active_assignments": StudentCounsellorAssignment.query.filter_by(
                    institution_id=institution_id, is_active=True
                ).count(),
                "active_invitations": InstitutionInvitation.query.filter_by(
                    institution_id=institution_id, consumed_at=None, revoked_at=None
                ).count(),
                "pending_privacy_requests": PrivacyRequest.query.filter_by(
                    institution_id=institution_id, status="pending"
                ).count(),
            }
        }
    )


@admin_bp.get("/institution/activity")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def institution_activity():
    institution_id = require_tenant()
    page, per_page = _page_args()
    pagination = (
        ActivityLog.query.filter_by(institution_id=institution_id)
        .order_by(ActivityLog.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    return jsonify(
        {
            "activity": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
        }
    )


@admin_bp.post("/institution/invitations")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def invite_member():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "email", "membership_role")
    role = validate_choice(payload["membership_role"], VALID_INVITATION_ROLES, "membership_role")
    invitation, code = create_invitation(
        require_tenant(), payload["email"], role, current_user.id
    )
    return jsonify(
        {"message": "Invitation created.", "invitation": invitation.to_dict(include_code=code)}
    ), 201


@admin_bp.get("/institution/invitations")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def list_invitations():
    invitations = (
        InstitutionInvitation.query.filter_by(institution_id=require_tenant())
        .order_by(InstitutionInvitation.created_at.desc())
        .all()
    )
    return jsonify({"invitations": [item.to_dict() for item in invitations]})


@admin_bp.post("/institution/invitations/<int:invitation_id>/revoke")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def revoke_invitation(invitation_id: int):
    institution_id = require_tenant()
    invitation = db.session.get(InstitutionInvitation, invitation_id)
    if invitation is None or invitation.institution_id != institution_id:
        raise ApiError("Invitation not found.", 404, "not_found")
    if invitation.revoked_at is None and invitation.consumed_at is None:
        invitation.revoked_at = utcnow()
        log_activity(
            current_user.id,
            "invitation_revoked",
            {"invitation_id": invitation.id},
            institution_id=institution_id,
            commit=False,
        )
        db.session.commit()
    return jsonify({"message": "Invitation revoked.", "invitation": invitation.to_dict()})


# ---------------------------------------------------------------------------
# Invitation preview and acceptance
# ---------------------------------------------------------------------------


@invitations_bp.get("/<code>")
def invitation_preview(code: str):
    enforce_named_limit("invitation_preview_ip", client_ip())
    return jsonify({"invitation": preview(code)})


@invitations_bp.post("/<code>/accept")
def invitation_accept(code: str):
    enforce_named_limit("invitation_accept_ip", client_ip())
    payload = request.get_json(silent=True) or {}
    invitation = require_invitation(code, payload.get("email"))

    if current_user.is_authenticated:
        user = current_user
    else:
        require_fields(payload, "email", "password")
        email = validated_email(payload["email"])
        user = find_user_by_email(email)
        if user is None or not user.check_password(payload["password"]):
            raise ApiError("Invalid email or password.", 401, "invalid_credentials")

    accept_existing_user(invitation, user, payload)
    if not current_user.is_authenticated:
        login_user(user)
    from app.services.tenant_service import auto_select_for_user

    auto_select_for_user(user)
    session["_session_version"] = user.session_version
    rotate_csrf_token()
    session.permanent = True
    return jsonify(
        {
            "message": "Invitation accepted.",
            "institution_id": invitation.institution_id,
            "membership_role": invitation.membership_role,
        }
    )


@invitations_bp.post("/<code>/register")
def invitation_register(code: str):
    enforce_named_limit("invitation_accept_ip", client_ip())
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "full_name", "password", "confirm_password")
    if not is_valid_name(payload["full_name"]):
        raise ApiError("Please enter a valid full name.", 400, "validation_error")
    invitation = require_invitation(code, payload.get("email"))
    user, invitation = register_invited_student(invitation, payload)
    login_user(user)
    from app.services.tenant_service import auto_select_for_user

    auto_select_for_user(user)
    session["_session_version"] = user.session_version
    rotate_csrf_token()
    session.permanent = True
    return jsonify(
        {
            "message": "Student account created and school invitation accepted.",
            "user": user.to_dict(),
            "institution_id": invitation.institution_id,
        }
    ), 201


# ---------------------------------------------------------------------------
# Student consent and privacy requests
# ---------------------------------------------------------------------------


@me_bp.get("/consents")
@login_required
def my_consents():
    return jsonify({"consents": [item.to_dict() for item in list_consents(current_user.id)]})


@me_bp.post("/consents/school")
@login_required
def grant_school_consent_endpoint():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "institution_id")
    try:
        institution_id = int(payload["institution_id"])
    except (TypeError, ValueError):
        raise ApiError("Invalid institution identifier.", 400, "validation_error")
    memberships = [
        item
        for item in active_memberships(current_user.id)
        if item.institution_id == institution_id and item.membership_role == "student"
    ]
    if not memberships:
        raise ApiError("You are not an active student member of that institution.", 403, "forbidden")
    record = grant_school_consent(current_user.id, institution_id, payload)
    return jsonify({"message": "School consent saved.", "consent": record.to_dict()}), 201


@me_bp.post("/consents/<int:consent_id>/withdraw")
@login_required
def withdraw_school_consent_endpoint(consent_id: int):
    record = db.session.get(StudentSchoolConsent, consent_id)
    if record is None or record.user_id != current_user.id:
        raise ApiError("Consent record not found.", 404, "not_found")
    institution_id = record.institution_id
    updated = withdraw_school_consent(current_user.id, institution_id)
    from app.services.tenant_service import current_membership

    membership = current_membership()
    if membership and membership.institution_id == institution_id:
        clear_active_institution()
    return jsonify(
        {
            "message": "School consent withdrawn. School staff access has been revoked.",
            "consent": updated.to_dict() if updated else None,
        }
    )


@me_bp.get("/privacy-requests")
@login_required
def my_privacy_requests():
    requests = (
        PrivacyRequest.query.filter_by(user_id=current_user.id)
        .order_by(PrivacyRequest.created_at.desc())
        .all()
    )
    return jsonify({"privacy_requests": [item.to_dict() for item in requests]})


@me_bp.post("/privacy-requests")
@login_required
def create_privacy_request():
    payload = request.get_json(silent=True) or {}
    request_type = validate_choice(
        payload.get("request_type"), VALID_PRIVACY_REQUEST_TYPES, "request_type"
    )
    if request_type is None:
        raise ApiError("request_type is required.", 400, "validation_error")
    details = clean_text(payload.get("details"), "details", 4000)
    if request_type == "correction" and not details:
        raise ApiError("Describe the correction you are requesting.", 400, "validation_error")
    institution_id = None
    if payload.get("institution_id") not in (None, ""):
        try:
            institution_id = int(payload["institution_id"])
        except (TypeError, ValueError):
            raise ApiError("Invalid institution identifier.", 400, "validation_error")
        if not any(
            item.institution_id == institution_id for item in active_memberships(current_user.id)
        ):
            raise ApiError(
                "You are not an active member of that institution.", 403, "forbidden"
            )
    record = PrivacyRequest(
        user_id=current_user.id,
        institution_id=institution_id,
        request_type=request_type,
        status="pending",
        details=details,
    )
    db.session.add(record)
    db.session.flush()
    log_activity(
        current_user.id,
        "privacy_request_created",
        {"privacy_request_id": record.id, "request_type": request_type},
        institution_id=institution_id,
        commit=False,
    )
    db.session.commit()
    return jsonify({"message": "Privacy request submitted.", "privacy_request": record.to_dict()}), 201


@admin_bp.get("/institution/privacy-requests")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def institution_privacy_requests():
    institution_id = require_tenant()
    records = (
        PrivacyRequest.query.filter_by(institution_id=institution_id)
        .order_by(PrivacyRequest.created_at.desc())
        .all()
    )
    return jsonify({"privacy_requests": [item.to_dict() for item in records]})


@admin_bp.patch("/institution/privacy-requests/<int:request_id>")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def review_privacy_request(request_id: int):
    institution_id = require_tenant()
    record = db.session.get(PrivacyRequest, request_id)
    if record is None or record.institution_id != institution_id:
        raise ApiError("Privacy request not found.", 404, "not_found")
    payload = request.get_json(silent=True) or {}
    status = validate_choice(
        payload.get("status"), ("pending", "in_progress", "completed", "rejected"), "status"
    )
    if status is None:
        raise ApiError("status is required.", 400, "validation_error")
    record.status = status
    record.reviewer_id = current_user.id
    record.reviewed_at = utcnow()
    record.resolution = clean_text(payload.get("resolution"), "resolution", 4000)
    log_activity(
        current_user.id,
        "privacy_request_reviewed",
        {"privacy_request_id": record.id, "status": status},
        institution_id=institution_id,
        commit=False,
    )
    db.session.commit()
    return jsonify(
        {"message": "Privacy request updated.", "privacy_request": record.to_dict()}
    )
