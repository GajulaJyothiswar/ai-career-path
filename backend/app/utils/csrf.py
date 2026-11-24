"""Session-backed CSRF protection for cookie-authenticated API mutations.

The CSRF token is kept in Flask's signed session cookie, which is HttpOnly and
unreadable by JavaScript. A second, readable cookie mirrors the token so the
single-page app can copy it into the ``X-CSRF-Token`` header. An attacker who
can trick a browser into sending the session cookie cannot read or guess the
header value.
"""

from __future__ import annotations

import secrets
from hmac import compare_digest

from flask import current_app, jsonify, request, session
from flask_login import current_user

from app.utils.errors import ApiError

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}

# Public authentication calls cannot rely on an existing login session. They
# are protected by rate limiting and validation instead.
EXEMPT_PATHS = {
    "/api/auth/csrf",
    "/api/auth/register",
    "/api/auth/verify-email",
    "/api/auth/resend-otp",
    "/api/auth/login",
    "/api/auth/forgot-password",
    "/api/auth/verify-reset-token",
    "/api/auth/reset-password",
}


def ensure_csrf_token() -> str:
    """Return the current session's CSRF token, creating one if needed."""
    token = session.get("csrf_token")
    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def rotate_csrf_token() -> str:
    """Replace the session CSRF token after an authentication boundary."""
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token


def set_csrf_cookie(response, token: str | None = None):
    """Attach the readable mirror cookie used by the frontend."""
    token = token or session.get("csrf_token")
    if token:
        response.set_cookie(
            current_app.config["CSRF_COOKIE_NAME"],
            token,
            max_age=int(current_app.config["PERMANENT_SESSION_LIFETIME"].total_seconds()),
            httponly=current_app.config["CSRF_COOKIE_HTTPONLY"],
            samesite=current_app.config["CSRF_COOKIE_SAMESITE"],
            secure=current_app.config["CSRF_COOKIE_SECURE"],
            path="/",
        )
    return response


def csrf_token_response():
    """Endpoint used by the SPA to obtain the token for the current session."""
    token = ensure_csrf_token()
    return set_csrf_cookie(jsonify({"csrfToken": token}), token)


def csrf_protect() -> None:
    """Reject state-changing authenticated requests without a valid token."""
    if request.method in SAFE_METHODS or request.path in EXEMPT_PATHS:
        return
    if not current_user.is_authenticated:
        return

    expected = session.get("csrf_token")
    supplied = (
        request.headers.get(current_app.config["CSRF_HEADER_NAME"], "")
        or request.form.get("csrf_token", "")
    )
    if not expected or not supplied or not compare_digest(str(expected), str(supplied)):
        raise ApiError(
            "Your session expired or the CSRF token is missing. Please refresh and try again.",
            403,
            "csrf_failed",
        )


def refresh_csrf_cookie(response):
    """Keep the readable cookie in sync with the signed session token."""
    if current_user.is_authenticated and session.get("csrf_token"):
        set_csrf_cookie(response)
    return response
