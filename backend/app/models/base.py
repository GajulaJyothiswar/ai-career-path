"""Shared mixins and many-to-many association tables."""

from __future__ import annotations

from datetime import datetime, timezone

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
