"""Lightweight, dependency-free validation helpers used by the API layer."""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
NAME_RE = re.compile(r"^[\w\s.'-]{2,150}$", re.UNICODE)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def is_valid_email(value) -> bool:
    if not isinstance(value, str):
        return False
    email = value.strip()
    return len(email) <= 255 and bool(EMAIL_RE.fullmatch(email))


def normalise_email(value: str) -> str:
    return value.strip().lower()


def is_valid_name(value) -> bool:
    return isinstance(value, str) and bool(NAME_RE.fullmatch(value.strip()))


def validated_email(value) -> str:
    """Normalise and validate an email, raising a JSON-friendly API error."""
    from .errors import ApiError

    if not isinstance(value, str):
        raise ApiError("Enter a valid email address.", 400, "validation_error")
    email = normalise_email(value)
    if not is_valid_email(email):
        raise ApiError("Enter a valid email address.", 400, "validation_error")
    return email


def validate_password(password) -> tuple[bool, str]:
    """Return (is_valid, message). Deliberately strict but explainable."""
    if not isinstance(password, str) or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must be at most 128 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain an uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain a lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must contain a number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain a special character."
    return True, ""


def require_fields(payload: dict, *fields: str) -> None:
    from .errors import ApiError

    missing = [field for field in fields if payload.get(field) in (None, "")]
    if missing:
        raise ApiError(f"Missing required field(s): {', '.join(missing)}.", 400, "validation_error")


def as_bool(value, default=False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return default


def clean_text(value, field: str, max_length: int, *, required: bool = False) -> str | None:
    """Return a stripped string within the column limit, or None when optional."""
    from .errors import ApiError

    if value is None:
        if required:
            raise ApiError(f"{field} is required.", 400, "validation_error")
        return None
    if not isinstance(value, str):
        raise ApiError(f"{field} must be text.", 400, "validation_error")
    text = value.strip()
    if required and not text:
        raise ApiError(f"{field} is required.", 400, "validation_error")
    if len(text) > max_length:
        raise ApiError(f"{field} must be at most {max_length} characters.", 400, "validation_error")
    return text or None


def validate_slug(value, max_length: int = 180) -> str:
    from .errors import ApiError

    slug = clean_text(value, "slug", max_length, required=True)
    if not SLUG_RE.fullmatch(slug):
        raise ApiError(
            "slug must use lowercase letters, numbers and single hyphens.",
            400,
            "validation_error",
        )
    return slug


def validate_url(value, field: str = "url", max_length: int = 500) -> str | None:
    from .errors import ApiError

    url = clean_text(value, field, max_length)
    if url is None:
        return None
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ApiError(f"{field} must be a valid http or https URL.", 400, "validation_error")
    return url


def validate_choice(value, choices: set[str] | tuple[str, ...], field: str, default=None):
    from .errors import ApiError

    if value is None:
        return default
    if not isinstance(value, str) or value.strip().lower() not in choices:
        raise ApiError(f"{field} must be one of: {', '.join(sorted(choices))}.", 400, "validation_error")
    return value.strip().lower()


def validate_non_negative_int(value, field: str, default=None) -> int | None:
    from .errors import ApiError

    if value in (None, ""):
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a whole number.", 400, "validation_error")
    if number < 0:
        raise ApiError(f"{field} cannot be negative.", 400, "validation_error")
    return number


def validate_state_applicability(value) -> list[str] | None:
    from .errors import ApiError

    if value in (None, ""):
        return None
    if isinstance(value, str):
        states = [item.strip() for item in re.split(r"[,\n|]", value) if item.strip()]
    elif isinstance(value, (list, tuple)):
        states = [clean_text(item, "state_applicability", 120, required=True) for item in value]
    else:
        raise ApiError("state_applicability must be a list of states or comma-separated text.", 400, "validation_error")
    if not states:
        return None
    if len(states) > 40 or any(len(state) > 120 for state in states):
        raise ApiError("state_applicability contains too many or overly long entries.", 400, "validation_error")
    return sorted(dict.fromkeys(states))


def validate_optional_date(value, field: str = "date") -> date | None:
    """Validate an optional ISO date; an empty value clears the field."""
    from .errors import ApiError

    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ApiError(f"{field} must be a YYYY-MM-DD date.", 400, "validation_error")
    try:
        parsed = date.fromisoformat(value.strip())
    except ValueError:
        raise ApiError(f"{field} must be a YYYY-MM-DD date.", 400, "validation_error")
    if parsed > date.today():
        raise ApiError(f"{field} cannot be in the future.", 400, "validation_error")
    return parsed


def validate_source_reference(value, verification_status: str, existing: str | None) -> str | None:
    from .errors import ApiError

    source = clean_text(value, "source_reference", 2000)
    effective_source = existing if value is None else source
    if verification_status == "verified" and not effective_source:
        raise ApiError("A source reference is required before a record can be verified.", 400, "validation_error")
    return source
