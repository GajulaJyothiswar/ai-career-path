"""Institution directory and tenant membership identities."""

from __future__ import annotations

from sqlalchemy import text

from app.extensions import db

from .base import TimestampMixin, utcnow

VALID_MEMBERSHIP_ROLES = ("student", "counsellor", "institution_admin")
VALID_MEMBERSHIP_STATUSES = ("active", "inactive")


class Institution(TimestampMixin, db.Model):
    __tablename__ = "institutions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(50), nullable=False, unique=True, index=True)
    institution_type = db.Column(db.String(50), nullable=False, default="school", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    memberships = db.relationship(
        "InstitutionMembership",
        backref="institution",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "institution_type": self.institution_type,
            "is_active": self.is_active,
        }


class InstitutionMembership(TimestampMixin, db.Model):
    __tablename__ = "institution_memberships"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    membership_role = db.Column(db.String(30), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    deactivated_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", backref="institution_memberships")

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "institution_id",
            "membership_role",
            name="uq_user_institution_membership_role",
        ),
        db.CheckConstraint(
            "membership_role IN ('student', 'counsellor', 'institution_admin')",
            name="ck_membership_role",
        ),
        db.CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_membership_status",
        ),
        # A student has at most one active school at a time. The equivalent
        # PostgreSQL and SQLite partial indexes are selected by dialect.
        db.Index(
            "uq_active_student_membership",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'active' AND membership_role = 'student'"),
            postgresql_where=text("status = 'active' AND membership_role = 'student'"),
        ),
    )

    @property
    def is_active(self) -> bool:
        return self.status == "active"

    def deactivate(self) -> None:
        if self.status == "active":
            self.status = "inactive"
            self.deactivated_at = utcnow()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "institution_id": self.institution_id,
            "institution": self.institution.to_dict() if self.institution else None,
            "membership_role": self.membership_role,
            "status": self.status,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
