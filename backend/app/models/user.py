"""User accounts, authentication and role support."""

from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

from .base import TimestampMixin

VALID_ROLES = ("student", "admin", "counsellor")


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student", index=True)
    is_email_verified = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    consent_data_collection = db.Column(db.Boolean, nullable=False, default=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    # Incrementing this invalidates every existing login session for the user.
    session_version = db.Column(db.Integer, nullable=False, default=0, server_default="0")

    student_profile = db.relationship(
        "StudentProfile",
        backref="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    counsellor_profile = db.relationship(
        "CounsellorProfile",
        backref="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    otps = db.relationship(
        "EmailVerificationOTP",
        backref="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="dynamic",
    )
    reset_tokens = db.relationship(
        "PasswordResetToken",
        backref="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="dynamic",
    )
    # Audit logs are intentionally retained but anonymised (user_id -> NULL)
    # when an account is deleted. passive_deletes lets the database apply the
    # declared ON DELETE SET NULL rule instead of the ORM deleting the logs.
    activities = db.relationship(
        "ActivityLog", backref="user", passive_deletes=True
    )

    __table_args__ = (
        db.CheckConstraint("role IN ('student', 'admin', 'counsellor')", name="ck_users_role"),
    )

    # Flask-Login interface. `is_active` is provided by the mapped column above.
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def get_id(self) -> str:
        return str(self.id)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256:600000")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def display_role(self) -> str:
        return self.role.replace("_", " ").title()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "is_email_verified": self.is_email_verified,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
