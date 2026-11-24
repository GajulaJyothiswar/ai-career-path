"""Shared mixins and many-to-many association tables."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def verification_label(status: str | None) -> str:
    """Return the single student-facing label for a catalogue record."""
    return "Verified" if status == "verified" else "Indicative"


def verification_note(status: str | None) -> str:
    """Return the explanation paired with a catalogue verification label."""
    if status == "verified":
        return (
            "Admin-reviewed catalogue record with a source reference. "
            "Confirm current eligibility with the institution before applying."
        )
    return (
        "Indicative guidance only. Verify current eligibility and availability "
        "with the institution or official portal."
    )


def source_label(record) -> str:
    """Student-facing source label derived from verification and source name."""
    name = getattr(record, "source_name", None)
    if getattr(record, "verification_status", None) == "verified":
        return f"Admin verified{f' · {name}' if name else ''}"
    return f"Indicative{f' · {name}' if name else ''}"


def freshness_label(record) -> str:
    """Age-based freshness label; never claims live verification."""
    # ``last_updated`` records edits, not verification. Only an explicit
    # verification date can support a freshness claim.
    checked = getattr(record, "last_verified_date", None)
    if checked is None:
        return "Not dated"
    days = (date.today() - checked).days
    if days < 0:
        return "Future date — review"
    if days > 365:
        return "Needs review"
    if days > 180:
        return "Check again soon"
    return "Recently checked"


def source_metadata(record) -> dict:
    """Structured source/freshness fields shared by catalogue serializers."""
    label = freshness_label(record)
    notes = {
        "Not dated": "No verification date recorded. Treat this entry as indicative.",
        "Future date — review": "The recorded date is in the future; ask an administrator to review it.",
        "Needs review": "This entry is over a year old. Confirm details with the official source.",
        "Check again soon": "This entry is several months old. Confirm current details before applying.",
        "Recently checked": "Recently checked, but eligibility can still change; confirm with the source.",
    }
    return {
        "source_name": getattr(record, "source_name", None),
        "source_url": getattr(record, "source_url", None),
        "last_verified_date": (
            record.last_verified_date.isoformat()
            if getattr(record, "last_verified_date", None)
            else None
        ),
        "applicable_conditions": getattr(record, "applicable_conditions", None),
        "source_label": source_label(record),
        "freshness_label": label,
        "freshness_note": notes[label],
    }


class TimestampMixin:
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


student_interests = db.Table(
    "student_interests",
    db.Column(
        "student_profile_id",
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "interest_id",
        db.Integer,
        db.ForeignKey("interests.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

student_strengths = db.Table(
    "student_strengths",
    db.Column(
        "student_profile_id",
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "strength_id",
        db.Integer,
        db.ForeignKey("strengths.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

career_interests = db.Table(
    "career_interests",
    db.Column(
        "career_id",
        db.Integer,
        db.ForeignKey("careers.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "interest_id",
        db.Integer,
        db.ForeignKey("interests.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

career_strengths = db.Table(
    "career_strengths",
    db.Column(
        "career_id",
        db.Integer,
        db.ForeignKey("careers.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "strength_id",
        db.Integer,
        db.ForeignKey("strengths.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
