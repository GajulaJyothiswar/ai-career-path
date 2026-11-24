"""PostgreSQL transaction-local tenant context helpers."""

from __future__ import annotations

from contextlib import contextmanager

from flask import has_request_context, session
from flask_login import current_user
from sqlalchemy import text

from app.extensions import db


def _settings(user_id, institution_id, authenticated=None) -> dict[str, str]:
    if authenticated is None:
        authenticated = user_id is not None
    return {
        "app.current_user_id": str(user_id) if user_id is not None else "",
        "app.current_tenant_id": str(institution_id) if institution_id is not None else "",
        "app.is_authenticated": "true" if authenticated else "false",
        "app.current_invitation_id": "",
    }


def apply_settings(executor, user_id, institution_id, authenticated=None) -> None:
    """Apply RLS settings to a connection/session executor in its transaction."""
    for name, value in _settings(user_id, institution_id, authenticated).items():
        executor.execute(
            text("SELECT set_config(:name, :value, true)"),
            {"name": name, "value": value},
        )


def refresh_request_settings() -> None:
    """Re-apply settings after the signed session's active tenant changes."""
    if not has_request_context():
        return
    if db.session.get_bind().dialect.name != "postgresql":
        return
    apply_settings(
        db.session,
        session.get("_user_id"),
        session.get("active_institution_id"),
    )


@contextmanager
def postgres_tenant_transaction(user_id=None, institution_id=None, authenticated=None):
    """Run a script/test transaction with explicit RLS context.

    This is for staging verification scripts, never for client requests.
    """
    connection = db.engine.connect()
    transaction = connection.begin()
    try:
        apply_settings(connection, user_id, institution_id, authenticated)
        yield connection
        transaction.commit()
    except Exception:
        transaction.rollback()
        raise
    finally:
        connection.close()


def validate_request_tenant() -> None:
    """Validate or auto-select the active institution in the signed session."""
    if not has_request_context():
        return

    from app.models import Institution, InstitutionMembership

    if not current_user.is_authenticated:
        session.pop("active_institution_id", None)
        return

    usable_ids = {
        item.id
        for item in Institution.query.filter(
            Institution.is_active.is_(True),
            Institution.verification_status == "verified",
        ).all()
    }
    memberships = InstitutionMembership.query.filter_by(
        user_id=current_user.id, status="active"
    ).all()
    usable_memberships = [
        membership for membership in memberships if membership.institution_id in usable_ids
    ]
    active = session.get("active_institution_id")

    if active is not None:
        try:
            active_id = int(active)
        except (TypeError, ValueError):
            session.pop("active_institution_id", None)
        else:
            if any(
                membership.institution_id == active_id
                for membership in usable_memberships
            ):
                return
            session.pop("active_institution_id", None)

    student_memberships = [
        membership
        for membership in usable_memberships
        if membership.membership_role == "student"
    ]
    if len(student_memberships) == 1:
        session["active_institution_id"] = student_memberships[0].institution_id
        refresh_request_settings()
        return

    if current_user.role in {"admin", "counsellor"}:
        staff_memberships = [
            membership
            for membership in usable_memberships
            if membership.membership_role in {"counsellor", "institution_admin"}
        ]
        if len(staff_memberships) == 1:
            session["active_institution_id"] = staff_memberships[0].institution_id
            refresh_request_settings()
            return

    session.pop("active_institution_id", None)
