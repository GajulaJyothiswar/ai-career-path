"""Security primitives: OTPs, reset tokens and audit logging."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import ActivityLog, EmailVerificationOTP, PasswordResetToken
from app.utils.errors import ApiError

HASH_METHOD = "pbkdf2:sha256:600000"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime | None) -> datetime | None:
    """SQLite may return naive datetimes; normalise before comparing."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def hash_secret(value: str) -> str:
    return generate_password_hash(value, method=HASH_METHOD)


def verify_secret(hash_value: str, candidate: str) -> bool:
    try:
        return check_password_hash(hash_value, candidate)
    except (ValueError, TypeError):
        return False


def bind_auth_context(user_id: int) -> None:
    """Bind a known user id to the current PostgreSQL transaction."""
    if db.session.get_bind().dialect.name != "postgresql":
        return
    db.session.execute(
        text("SELECT set_config('app.current_user_id', :value, true)"),
        {"value": str(user_id)},
    )
    db.session.execute(text("SELECT set_config('app.is_authenticated', 'true', true)"))


def find_user_by_email(email: str):
    """Find a user without allowing unauthenticated RLS clients to scan users.

    PostgreSQL uses an id-only SECURITY DEFINER lookup, then binds that id as the
    transaction's current user so the normal RLS-protected ORM query can load
    the record. SQLite keeps the original direct lookup for unit tests.
    """
    from app.models import User

    if db.session.get_bind().dialect.name != "postgresql":
        return User.query.filter_by(email=email).first()

    user_id = db.session.execute(
        text("SELECT app_find_user_by_email(:email)"), {"email": email}
    ).scalar()
    if user_id is None:
        return None
    bind_auth_context(int(user_id))
    return db.session.get(User, int(user_id))


def token_digest(token: str) -> str:
    """Fast, non-reversible lookup hash for high-entropy reset tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def create_otp(user) -> str:
    """Create a fresh OTP and invalidate any outstanding codes for this user."""
    now = utcnow()
    EmailVerificationOTP.query.filter(
        EmailVerificationOTP.user_id == user.id,
        EmailVerificationOTP.consumed_at.is_(None),
    ).update({EmailVerificationOTP.consumed_at: now}, synchronize_session=False)

    code = generate_otp()
    record = EmailVerificationOTP(
        user_id=user.id,
        otp_hash=hash_secret(code),
        expires_at=now + timedelta(minutes=current_app.config["OTP_EXPIRY_MINUTES"]),
    )
    db.session.add(record)
    db.session.commit()
    return code


def verify_otp(user, code: str) -> None:
    record = (
        EmailVerificationOTP.query.filter_by(user_id=user.id, consumed_at=None)
        .order_by(EmailVerificationOTP.created_at.desc())
        .first()
    )
    if record is None:
        raise ApiError("No active verification code found. Please request a new one.", 400, "invalid_otp")

    expires_at = aware(record.expires_at)
    if expires_at and expires_at < utcnow():
        record.consumed_at = utcnow()
        db.session.commit()
        raise ApiError("This verification code has expired. Please request a new one.", 400, "expired_otp")

    if record.attempts >= current_app.config["OTP_MAX_ATTEMPTS"]:
        record.consumed_at = utcnow()
        db.session.commit()
        raise ApiError("Too many incorrect attempts. Please request a new code.", 429, "too_many_attempts")

    if not verify_secret(record.otp_hash, str(code).strip()):
        record.attempts += 1
        db.session.commit()
        raise ApiError("Incorrect verification code.", 400, "invalid_otp")

    record.consumed_at = utcnow()
    db.session.commit()


def resend_cooldown_remaining(user) -> int:
    """Seconds remaining before another OTP may be requested."""
    record = (
        EmailVerificationOTP.query.filter_by(user_id=user.id)
        .order_by(EmailVerificationOTP.created_at.desc())
        .first()
    )
    if record is None:
        return 0
    created = aware(record.created_at)
    if created is None:
        return 0
    elapsed = (utcnow() - created).total_seconds()
    cooldown = current_app.config["OTP_RESEND_COOLDOWN_SECONDS"]
    return max(0, int(cooldown - elapsed))


def invalidate_reset_tokens(user_id: int, except_id: int | None = None) -> None:
    """Consume every outstanding reset token for a user.

    The caller commits. ``except_id`` is used when consuming a token that has
    already been validated, avoiding a redundant update.
    """
    query = PasswordResetToken.query.filter_by(user_id=user_id, consumed_at=None)
    if except_id is not None:
        query = query.filter(PasswordResetToken.id != except_id)
    query.update({PasswordResetToken.consumed_at: utcnow()}, synchronize_session=False)


def create_password_reset_token(user) -> str:
    # Only the newest reset request is usable; older links stop working.
    invalidate_reset_tokens(user.id)
    token = secrets.token_urlsafe(32)
    record = PasswordResetToken(
        user_id=user.id,
        token_hash=token_digest(token),
        expires_at=utcnow()
        + timedelta(minutes=current_app.config["PASSWORD_RESET_EXPIRY_MINUTES"]),
    )
    db.session.add(record)
    db.session.commit()
    return token


def find_valid_reset_token(token: str) -> PasswordResetToken:
    if not isinstance(token, str) or not 20 <= len(token) <= 200:
        raise ApiError("Invalid or expired reset token.", 400, "invalid_token")

    record = PasswordResetToken.query.filter_by(
        token_hash=token_digest(token), consumed_at=None
    ).first()
    if record is None:
        raise ApiError("Invalid or expired reset token.", 400, "invalid_token")
    expires_at = aware(record.expires_at)
    if expires_at and expires_at < utcnow():
        record.consumed_at = utcnow()
        db.session.commit()
        raise ApiError("Invalid or expired reset token.", 400, "invalid_token")
    return record


def log_activity(
    user_id: int | None,
    action: str,
    details: dict | None = None,
    institution_id: int | None = None,
    *,
    commit: bool = True,
) -> None:
    from flask import has_request_context, request, session

    if institution_id is None:
        raw = session.get("active_institution_id")
        try:
            institution_id = int(raw) if raw is not None else None
        except (TypeError, ValueError):
            institution_id = None

    entry = ActivityLog(
        user_id=user_id,
        institution_id=institution_id,
        action=action,
        details=details or {},
        ip_address=request.remote_addr if has_request_context() else None,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
