"""Validated active-school selection and student portability endpoints."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.services.auth_service import log_activity
from app.services.tenant_service import (
    clear_active_institution,
    current_membership,
    leave_school,
    list_selectable_institutions,
    require_membership,
    set_active_institution,
    transfer_student,
)
from app.utils.errors import ApiError
from app.utils.validators import require_fields
from .decorators import membership_required, roles_required

bp = Blueprint("tenants", __name__, url_prefix="/tenants")


@bp.get("")
@login_required
def list_tenants():
    institutions = list_selectable_institutions()
    return jsonify(
        {
            "institutions": [item.to_dict() for item in institutions],
            "active_institution_id": current_membership().institution_id
            if current_membership()
            else None,
        }
    )


@bp.get("/active")
@login_required
def active_tenant():
    membership = current_membership()
    return jsonify(
        {
            "active_institution": membership.institution.to_dict() if membership else None,
            "membership_role": membership.membership_role if membership else None,
        }
    )


@bp.post("/active")
@login_required
def select_active_tenant():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "institution_id")
    membership = set_active_institution(payload["institution_id"])
    log_activity(
        current_user.id,
        "tenant_selected",
        {"institution_id": membership.institution_id},
        institution_id=membership.institution_id,
    )
    db.session.commit()
    return jsonify(
        {
            "message": "Active institution updated.",
            "active_institution": membership.institution.to_dict(),
            "membership_role": membership.membership_role,
        }
    )


@bp.post("/leave")
@login_required
@membership_required("student")
def leave_active_school():
    membership = current_membership()
    institution_id = membership.institution_id
    leave_school(current_user.id)
    return jsonify({"message": "You have left the school. Your account and progress were retained.", "institution_id": institution_id})


@bp.post("/students/<int:student_user_id>/transfer")
@login_required
@roles_required("admin")
def transfer_student_school(student_user_id: int):
    """Controlled Phase 3 transfer; full school request workflow is Phase 4."""
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "institution_id")
    membership = transfer_student(student_user_id, payload["institution_id"])
    return jsonify(
        {
            "message": "Student membership transferred.",
            "student_user_id": student_user_id,
            "institution": membership.institution.to_dict(),
        }
    )
