"""School onboarding invitations, consent and privacy request records."""

from __future__ import annotations

from sqlalchemy import text

from app.extensions import db

from .base import TimestampMixin, utcnow

VALID_INVITATION_ROLES = ("student", "counsellor")
VALID_PRIVACY_REQUEST_TYPES = ("access", "correction", "withdraw_consent", "delete")
VALID_PRIVACY_REQUEST_STATUSES = ("pending", "in_progress", "completed", "rejected")


def _iso(value):
    return value.isoformat() if value else None


def _aware(value):
    """SQLite returns naive datetimes even for timezone-aware columns."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=utcnow().tzinfo)
    return value


class InstitutionInvitation(TimestampMixin, db.Model):
    __tablename__ = "institution_invitations"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email = db.Column(db.String(255), nullable=False, index=True)
    membership_role = db.Column(db.String(30), nullable=False, index=True)
    code_hash = db.Column(db.String(255), nullable=False, unique=True, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    institution = db.relationship("Institution", backref="invitations")

    __table_args__ = (
        db.CheckConstraint(
            "membership_role IN ('student', 'counsellor')",
            name="ck_invitation_membership_role",
        ),
    )

    @property
    def status(self) -> str:
        if self.revoked_at is not None:
            return "revoked"
        if self.consumed_at is not None:
            return "consumed"
        if self.expires_at is not None and _aware(self.expires_at) < utcnow():
            return "expired"
        return "active"

    def is_usable(self, email: str | None = None) -> bool:
        if self.status != "active":
            return False
        if email is not None and self.email.strip().lower() != email.strip().lower():
            return False
        return self.institution is not None and self.institution.is_verified

    def to_dict(self, *, include_code: str | None = None) -> dict:
        data = {
            "id": self.id,
            "institution_id": self.institution_id,
            "institution_name": self.institution.name if self.institution else None,
            "email": self.email,
            "membership_role": self.membership_role,
            "status": self.status,
            "expires_at": _iso(self.expires_at),
            "consumed_at": _iso(self.consumed_at),
            "revoked_at": _iso(self.revoked_at),
            "accepted_by_id": self.accepted_by_id,
            "created_at": _iso(self.created_at),
        }
        if include_code is not None:
            data["code"] = include_code
        return data


class StudentSchoolConsent(TimestampMixin, db.Model):
    __tablename__ = "student_school_consents"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    school_participation = db.Column(db.Boolean, nullable=False, default=False)
    data_sharing = db.Column(db.Boolean, nullable=False, default=False)
    counsellor_access = db.Column(db.Boolean, nullable=False, default=False)
    guardian_required = db.Column(db.Boolean, nullable=False, default=False)
    guardian_name = db.Column(db.String(150), nullable=True)
    guardian_relationship = db.Column(db.String(80), nullable=True)
    guardian_email = db.Column(db.String(255), nullable=True)
    guardian_consent = db.Column(db.Boolean, nullable=False, default=False)
    guardian_consent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    granted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    withdrawn_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", backref="school_consents")
    institution = db.relationship("Institution", backref="student_consents")

    __table_args__ = (
        db.Index(
            "uq_active_student_school_consent",
            "user_id",
            "institution_id",
            unique=True,
            sqlite_where=text("withdrawn_at IS NULL"),
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    @property
    def is_active(self) -> bool:
        return (
            self.withdrawn_at is None
            and self.school_participation
            and self.data_sharing
            and (not self.guardian_required or self.guardian_consent)
        )

    def allows_counsellor(self) -> bool:
        return self.is_active and self.counsellor_access

    def withdraw(self) -> None:
        if self.withdrawn_at is None:
            self.withdrawn_at = utcnow()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "institution_id": self.institution_id,
            "institution_name": self.institution.name if self.institution else None,
            "school_participation": self.school_participation,
            "data_sharing": self.data_sharing,
            "counsellor_access": self.counsellor_access,
            "guardian_required": self.guardian_required,
            "guardian_name": self.guardian_name,
            "guardian_relationship": self.guardian_relationship,
            "guardian_email": self.guardian_email,
            "guardian_consent": self.guardian_consent,
            "guardian_consent_at": _iso(self.guardian_consent_at),
            "granted_at": _iso(self.granted_at),
            "withdrawn_at": _iso(self.withdrawn_at),
            "is_active": self.is_active,
        }


class PrivacyRequest(TimestampMixin, db.Model):
    __tablename__ = "privacy_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    request_type = db.Column(db.String(30), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    details = db.Column(db.Text, nullable=True)
    resolution = db.Column(db.Text, nullable=True)
    reviewer_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", foreign_keys=[user_id], backref="privacy_requests")

    __table_args__ = (
        db.CheckConstraint(
            "request_type IN ('access', 'correction', 'withdraw_consent', 'delete')",
            name="ck_privacy_request_type",
        ),
        db.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'rejected')",
            name="ck_privacy_request_status",
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_email": self.user.email if self.user else None,
            "institution_id": self.institution_id,
            "request_type": self.request_type,
            "status": self.status,
            "details": self.details,
            "resolution": self.resolution,
            "reviewer_id": self.reviewer_id,
            "reviewed_at": _iso(self.reviewed_at),
            "created_at": _iso(self.created_at),
            "updated_at": _iso(self.updated_at),
        }
