"""Catalogue seed safety tests."""

from app.extensions import db
from app.models import Career, CareerRequiredSkill
from app.seeds.seed_careers import seed_careers


def test_routine_reseed_does_not_overwrite_admin_catalogue_edits(app):
    seed_careers()
    career = Career.query.filter_by(slug="software-developer").first()
    removed_link = career.required_skills[0]
    removed_skill_id = removed_link.skill_id

    db.session.delete(removed_link)
    career.interests = []
    career.strengths = []
    db.session.flush()

    seed_careers(force=False)
    db.session.expire_all()

    refreshed = Career.query.filter_by(slug="software-developer").first()
    assert removed_skill_id not in {
        link.skill_id for link in CareerRequiredSkill.query.filter_by(career_id=refreshed.id).all()
    }
    assert refreshed.interest_names() == []
    assert refreshed.strength_names() == []
