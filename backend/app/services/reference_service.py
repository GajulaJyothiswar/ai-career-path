"""Idempotent seeding of reference lists used by the questionnaire."""

from __future__ import annotations

from app.data.options import INTERESTS, SKILLS, STRENGTHS
from app.extensions import db
from app.models import Interest, Skill, Strength


def ensure_reference_data() -> None:
    """Create missing interest, strength and skill records. Safe to call repeatedly."""
    changed = False

    for name in INTERESTS:
        if Interest.query.filter_by(name=name).first() is None:
            db.session.add(Interest(name=name, category="interest", is_active=True))
            changed = True

    for name in STRENGTHS:
        if Strength.query.filter_by(name=name).first() is None:
            db.session.add(Strength(name=name, category="strength", is_active=True))
            changed = True

    for name in SKILLS:
        if Skill.query.filter_by(name=name).first() is None:
            db.session.add(Skill(name=name, category="skill"))
            changed = True

    if changed:
        db.session.commit()
