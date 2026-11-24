"""Authentication endpoints: registration, verification, sessions and password reset."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request, session
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import StudentProfile, User
from app.services.auth_service import (
    create_otp,
    bind_auth_context,
    create_password_reset_token,
    find_user_by_email,
    find_valid_reset_token,
    invalidate_reset_tokens,
    log_activity,
    resend_cooldown_remaining,
    utcnow,
    verify_otp,
)
from app.services.mail_service import deliver_password_reset_code, deliver_verification_code, smtp_configured
from app.services.rate_limit_service import client_ip, enforce_named_limit
from app.utils.csrf import csrf_token_response, rotate_csrf_token
from app.utils.errors import ApiError
from app.utils.validators import (
    as_bool,
    is_valid_email,
    is_valid_name,
    normalise_email,
    require_fields,
    validate_password,
    validated_email,
)

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.get("/csrf")
def csrf_token():
    return csrf_token_response()


def dashboard_path(role: str) -> str:
    return {
        "student": "/student/dashboard",
        "admin": "/admin/dashboard",
        "counsellor": "/counsellor/dashboard",
    }.get(role, "/")


def user_payload(user: User) -> dict:
    from app.services.tenant_service import active_memberships, current_membership

    payload = user.to_dict()
    payload["dashboard"] = dashboard_path(user.role)
    payload["memberships"] = [item.to_dict() for item in active_memberships(user.id)]
    membership = current_membership() if current_user.is_authenticated and current_user.id == user.id else None
    payload["active_institution_id"] = membership.institution_id if membership else None
    payload["active_membership_role"] = membership.membership_role if membership else None
    if user.student_profile:
        payload["profile_completion"] = user.student_profile.completion_percent()
        payload["onboarding_completed"] = user.student_profile.onboarding_completed
    if user.counsellor_profile:
        payload["counsellor_profile_id"] = user.counsellor_profile.id
    return payload


@bp.post("/register")
def register():
    enforce_named_limit("register_ip", client_ip())
    data = request.get_json(silent=True) or {}
    require_fields(data, "full_name", "email", "password", "confirm_password")

    if not is_valid_name(data["full_name"]):
        raise ApiError("Please enter a valid full name.", 400, "validation_error")

    email = validated_email(data["email"])

    requested_role = data.get("role", "student")
    if requested_role != "student":
        raise ApiError(
            "Public registration is only available for students. "
            "Counsellor accounts are created by an administrator.",
            403,
            "forbidden",
        )

    if data["password"] != data["confirm_password"]:
        raise ApiError("Passwords do not match.", 400, "validation_error")
    valid, message = validate_password(data["password"])
    if not valid:
        raise ApiError(message, 400, "weak_password")

    if not as_bool(data.get("consent_data_collection"), False):
        raise ApiError(
            "Consent to store your profile data is required to create an account.",
            400,
            "consent_required",
        )

    if find_user_by_email(email):
        raise ApiError("An account with this email already exists.", 409, "email_exists")

    user = User(
        full_name=data["full_name"].strip(),
        email=email,
        role="student",
        is_email_verified=False,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(data["password"])
    user.student_profile = StudentProfile(user=user)
    db.session.add(user)
    db.session.commit()

    code = create_otp(user)
    deliver_verification_code(user.email, code)
    log_activity(user.id, "register", {"role": "student"})

    response = {
        "message": "Account created. Verify your email to continue.",
        "email": user.email,
        "verification_required": True,
    }
    if not smtp_configured() and current_app.config.get("DEV_OTP_TO_CONSOLE"):
        response["dev_otp"] = code
    return jsonify(response), 201


@bp.post("/verify-email")
def verify_email():
    data = request.get_json(silent=True) or {}
    require_fields(data, "email", "otp")

    email = validated_email(data["email"])
    enforce_named_limit("verify_email_ip", client_ip())
    enforce_named_limit("verify_email_email", email)
    user = find_user_by_email(email)
    if user is None:
        raise ApiError("Invalid email or verification code.", 400, "invalid_otp")
    if user.is_email_verified:
        # Deliberately do not return account details from an unauthenticated endpoint.
        return jsonify({"message": "Email is already verified."})

    verify_otp(user, str(data["otp"]))
    user.is_email_verified = True
    log_activity(user.id, "email_verified")
    db.session.commit()
    return jsonify({"message": "Email verified successfully. You can sign in now."})


@bp.post("/resend-otp")
def resend_otp():
    data = request.get_json(silent=True) or {}
    require_fields(data, "email")
    email = validated_email(data["email"])
    enforce_named_limit("resend_otp_ip", client_ip())
    enforce_named_limit("resend_otp_email", email)
    user = find_user_by_email(email)

    # Generic response for unknown emails avoids account enumeration.
    if user is None or user.is_email_verified:
        return jsonify({"message": "If the account needs verification, a new code has been sent."})

    remaining = resend_cooldown_remaining(user)
    if remaining > 0:
        raise ApiError(
            f"Please wait {remaining} seconds before requesting another code.",
            429,
            "rate_limited",
            headers={"Retry-After": str(remaining)},
        )

    code = create_otp(user)
    deliver_verification_code(user.email, code)
    response = {
        "message": "A new verification code has been sent.",
        "retry_after_seconds": current_app.config["OTP_RESEND_COOLDOWN_SECONDS"],
    }
    if not smtp_configured() and current_app.config.get("DEV_OTP_TO_CONSOLE"):
        response["dev_otp"] = code
    return jsonify(response)


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    require_fields(data, "email", "password")

    email = validated_email(data["email"])
    enforce_named_limit("login_email", email)
    enforce_named_limit("login_ip", client_ip())
    user = find_user_by_email(email)
    if user is None or not user.check_password(data["password"]):
        raise ApiError("Invalid email or password.", 401, "invalid_credentials")
    if not user.is_active:
        raise ApiError("This account has been deactivated. Please contact support.", 403, "forbidden")
    if not user.is_email_verified:
        raise ApiError("Please verify your email before logging in.", 403, "email_not_verified")

    login_user(user, remember=as_bool(data.get("remember"), False))
    from app.services.tenant_service import auto_select_for_user

    auto_select_for_user(user)
    # A fresh login always binds the session to the user's current version and
    # rotates the CSRF token so a pre-login token cannot survive authentication.
    session["_session_version"] = user.session_version
    rotate_csrf_token()
    session.permanent = True
    user.last_login_at = utcnow()
    log_activity(user.id, "login")
    db.session.commit()
    return jsonify({"message": "Logged in successfully.", "user": user_payload(user)})


@bp.post("/logout")
@login_required
def logout():
    log_activity(current_user.id, "logout")
    logout_user()
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@bp.get("/me")
@login_required
def me():
    return jsonify({"user": user_payload(current_user)})


@bp.post("/forgot-password")
def forgot_password():
    data = request.get_json(silent=True) or {}
    require_fields(data, "email")
    email = validated_email(data["email"])
    enforce_named_limit("forgot_password_ip", client_ip())
    enforce_named_limit("forgot_password_email", email)
    user = find_user_by_email(email)

    response = {
        "message": "If an account exists, password reset instructions have been sent."
    }
    if user and user.is_active:
        token = create_password_reset_token(user)
        deliver_password_reset_code(user.email, token)
        if not smtp_configured() and current_app.config.get("DEV_OTP_TO_CONSOLE"):
            response["dev_token"] = token
    return jsonify(response)


@bp.post("/verify-reset-token")
def check_reset_token():
    # Token verification must not place the secret in a URL, query string,
    # browser history or proxy access log.
    enforce_named_limit("reset_token_ip", client_ip())
    data = request.get_json(silent=True) or {}
    require_fields(data, "token")
    try:
        find_valid_reset_token(str(data["token"]))
    except ApiError:
        return jsonify({"valid": False}), 400
    return jsonify({"valid": True})


@bp.post("/reset-password")
def reset_password():
    enforce_named_limit("reset_token_ip", client_ip())
    data = request.get_json(silent=True) or {}
    require_fields(data, "token", "new_password", "confirm_password")

    if data["new_password"] != data["confirm_password"]:
        raise ApiError("Passwords do not match.", 400, "validation_error")
    valid, message = validate_password(data["new_password"])
    if not valid:
        raise ApiError(message, 400, "weak_password")

    record = find_valid_reset_token(data["token"])
    bind_auth_context(record.user_id)
    user = db.session.get(User, record.user_id)
    if user is None or not user.is_active:
        raise ApiError("Invalid or expired reset token.", 400, "invalid_token")

    user.set_password(data["new_password"])
    # Invalidate every token and every existing login session for this user.
    user.session_version += 1
    invalidate_reset_tokens(user.id, except_id=record.id)
    record.consumed_at = utcnow()
    log_activity(user.id, "password_reset")
    db.session.commit()

    logout_user()
    session.clear()
    return jsonify({"message": "Password reset successfully. Please log in."})
