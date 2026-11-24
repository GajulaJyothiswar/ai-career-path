"""Idempotent seeder for the indicative career catalogue."""

from __future__ import annotations

from datetime import date

from app.extensions import db
from app.models import (
    Career,
    CareerOpportunity,
    CareerRequiredSkill,
    Course,
    EducationPathway,
    Interest,
    LearningResource,
    Skill,
    Strength,
)
from app.services.reference_service import ensure_reference_data

from .career_data import CAREERS, PATHWAYS, REFERENCE, RESOURCES


def _get_or_create(model, lookup: dict, defaults: dict | None = None):
    record = model.query.filter_by(**lookup).first()
    if record:
        return record, False
    record = model(**lookup, **(defaults or {}))
    db.session.add(record)
    db.session.flush()
    return record, True


def _ensure_skill(name: str) -> Skill:
    skill = Skill.query.filter_by(name=name).first()
    if skill is None:
        skill = Skill(name=name, category="career-requirement")
        db.session.add(skill)
        db.session.flush()
    return skill


def seed_careers(force: bool = False) -> dict:
    """Populate reference tables and careers. Returns a summary dictionary."""
    ensure_reference_data()
    counts = {"pathways": 0, "careers": 0, "courses": 0, "resources": 0, "updated": 0}

    for item in PATHWAYS:
        _, created = _get_or_create(
            EducationPathway,
            {"name": item["name"]},
            {
                "category": item["category"],
                "description": item["description"],
                "typical_duration": item["typical_duration"],
                "eligibility": item["eligibility"] + " " + REFERENCE,
                "state_applicability": ["All India"],
                "source_reference": REFERENCE,
                "verification_status": "indicative",
                "is_active": True,
            },
        )
        counts["pathways"] += int(created)

    resource_by_key: dict[str, LearningResource] = {}
    for key, (title, provider, url, resource_type, hours) in RESOURCES.items():
        resource, created = _get_or_create(
            LearningResource,
            {"title": title},
            {
                "provider": provider,
                "url": url,
                "resource_type": resource_type,
                "duration_hours": hours,
                "cost_type": "Free or low cost — verify",
                "language": "English",
                "is_active": True,
                "source_reference": REFERENCE,
                "verification_status": "indicative",
            },
        )
        resource_by_key[key] = resource
        counts["resources"] += int(created)

    for item in CAREERS:
        pathway = EducationPathway.query.filter_by(name=item["pathway"]).first()
        career, created = _get_or_create(
            Career,
            {"slug": item["slug"]},
            {
                "name": item["name"],
                "category": item["category"],
                "description": item["description"],
                "eligibility": item["eligibility"] + " " + REFERENCE,
                "education_pathway_id": pathway.id if pathway else None,
                "duration": item["duration"],
                "state_applicability": item["state_applicability"],
                "source_reference": item["source_reference"],
                "verification_status": "indicative",
                "last_updated": date.today(),
                "is_active": True,
            },
        )
        if created:
            counts["careers"] += 1
        elif force:
            career.name = item["name"]
            career.category = item["category"]
            career.description = item["description"]
            career.eligibility = item["eligibility"] + " " + REFERENCE
            career.education_pathway_id = pathway.id if pathway else None
            career.duration = item["duration"]
            career.state_applicability = item["state_applicability"]
            career.source_reference = item["source_reference"]
            career.last_updated = date.today()
            counts["updated"] += 1

        # Catalogue relationships are managed by admins after the first seed.
        # A routine reseed must not silently undo those edits; --force remains
        # the explicit reset-to-seed operation.
        if created or force:
            # Required skills
            desired_skills = {}
            for name, importance, priority in item["required_skills"]:
                skill = _ensure_skill(name)
                desired_skills[skill.id] = (importance, priority)
                link = CareerRequiredSkill.query.filter_by(
                    career_id=career.id, skill_id=skill.id
                ).first()
                if link is None:
                    db.session.add(
                        CareerRequiredSkill(
                            career_id=career.id,
                            skill_id=skill.id,
                            importance=importance,
                            priority=priority,
                        )
                    )
                else:
                    link.importance = importance
                    link.priority = priority
            for link in CareerRequiredSkill.query.filter_by(career_id=career.id).all():
                if link.skill_id not in desired_skills:
                    db.session.delete(link)

            # Interests and strengths
            career.interests = [
                Interest.query.filter_by(name=name).first()
                for name in item["interests"]
                if Interest.query.filter_by(name=name).first()
            ]
            career.strengths = [
                Strength.query.filter_by(name=name).first()
                for name in item["strengths"]
                if Strength.query.filter_by(name=name).first()
            ]

            # Career opportunities
            existing_opportunities = {opp.title: opp for opp in career.opportunities}
            for title in item["opportunities"]:
                if title not in existing_opportunities:
                    db.session.add(CareerOpportunity(career_id=career.id, title=title))

        # Courses
        for course_name in item["courses"]:
            _, course_created = _get_or_create(
                Course,
                {"name": course_name, "career_id": career.id},
                {
                    "category": item["category"],
                    "description": f"Indicative route towards {item['name']}. {REFERENCE}",
                    "eligibility": item["eligibility"] + " " + REFERENCE,
                    "education_pathway_id": pathway.id if pathway else None,
                    "duration": item["duration"],
                    "state_applicability": item["state_applicability"],
                    "source_reference": REFERENCE,
                    "verification_status": "indicative",
                    "is_active": True,
                },
            )
            counts["courses"] += int(course_created)

        # Learning resources
        if created or force:
            career.resources = [
                resource_by_key[key] for key in item["resources"] if key in resource_by_key
            ]

    db.session.commit()
    return counts
