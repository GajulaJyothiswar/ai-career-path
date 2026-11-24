"""Small SQLite-backed fixed-window rate limiter for sensitive API calls."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import current_app, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import RateLimitCounter
from app.services.auth_service import utcnow
from app.utils.errors import ApiError


def client_ip() -> str:
    return request.remote_addr or "unknown"


def _window_start(now: datetime, window_seconds: int) -> datetime:
    window_epoch = int(now.timestamp()) // window_seconds * window_seconds
    return datetime.fromtimestamp(window_epoch, tz=timezone.utc)


def enforce_rate_limit(bucket: str, limit: int, window_seconds: int) -> None:
    """Increment a named counter or raise a 429 with ``Retry-After``."""
    now = utcnow()
    window_start = _window_start(now, window_seconds)
    clean_before = now - timedelta(hours=24)
    RateLimitCounter.query.filter(RateLimitCounter.window_start < clean_before).delete(
        synchronize_session=False
    )

    for _ in range(2):
        row = RateLimitCounter.query.filter_by(
            bucket=bucket[:255], window_start=window_start
        ).first()
        if row is None:
            row = RateLimitCounter(bucket=bucket[:255], window_start=window_start, count=1)
            db.session.add(row)
        else:
            if row.count >= limit:
                retry_after = max(1, int(window_start.timestamp() + window_seconds - now.timestamp()))
                raise ApiError(
                    "Too many attempts. Please try again later.",
                    429,
                    "rate_limited",
                    headers={"Retry-After": str(retry_after)},
                )
            row.count += 1

        try:
            db.session.commit()
            return
        except IntegrityError:
            db.session.rollback()

    raise ApiError("Too many concurrent requests. Please try again.", 429, "rate_limited")


def enforce_named_limit(name: str, identifier: str) -> None:
    """Apply a configured ``(limit, window_seconds)`` bucket."""
    limit, window_seconds = current_app.config["RATE_LIMITS"][name]
    enforce_rate_limit(f"{name}:{identifier}", limit, window_seconds)
