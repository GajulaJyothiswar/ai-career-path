"""Reusable authorization decorators for API endpoints."""

from __future__ import annotations

from functools import wraps

from flask import current_app
from flask_login import current_user

from app.utils.errors import ApiError


def roles_required(*allowed_roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                raise ApiError("Authentication is required.", 401, "unauthorized")
            if current_user.role not in allowed_roles:
                current_app.logger.warning(
                    "Denied access for user %s (role=%s) to %s",
                    current_user.id,
                    current_user.role,
                    view.__name__,
                )
                raise ApiError("You do not have permission to use this endpoint.", 403, "forbidden")
            if not current_user.is_active:
                raise ApiError("This account is inactive.", 403, "forbidden")
            return view(*args, **kwargs)

        return wrapped

    return decorator


def verified_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_email_verified:
            raise ApiError("Please verify your email address first.", 403, "email_not_verified")
        return view(*args, **kwargs)

    return wrapped
