"""Career, pathway, course, skill and learning-resource catalogue."""

from __future__ import annotations

from app.extensions import db

from .base import (
    TimestampMixin,
    career_interests,
    career_strengths,
    source_metadata,
    verification_label,
    verification_note,
)


class EducationPathway(TimestampMixin, db.Model):
    __tablename__ = "education_pathways"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True, index=True)
    category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    typical_duration = db.Column(db.String(80), nullable=True)
    eligibility = db.Column(db.Text, nullable=True)
    state_applicability = db.Column(db.JSON, nullable=True)
    source_reference = db.Column(db.Text, nullable=True)
    source_name = db.Column(db.String(150), nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    last_verified_date = db.Column(db.Date, nullable=True)
    applicable_conditions = db.Column(db.Text, nullable=True)
    verification_status = db.Column(db.String(30), nullable=False, default="indicative")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    careers = db.relationship("Career", backref="pathway")
    courses = db.relationship("Course", backref="pathway")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "is_active": self.is_active,
            "category": self.category,
            "description": self.description,
            "typical_duration": self.typical_duration,
            "eligibility": self.eligibility,
            "state_applicability": self.state_applicability,
            "source_reference": self.source_reference,
            "verification_status": self.verification_status,
            "verification_label": verification_label(self.verification_status),
            "verification_note": verification_note(self.verification_status),
            **source_metadata(self),
        }


class Skill(TimestampMixin, db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True, index=True)
    category = db.Column(db.String(80), nullable=True)
    description = db.Column(db.Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
        }


class Career(TimestampMixin, db.Model):
    __tablename__ = "careers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    slug = db.Column(db.String(180), nullable=False, unique=True, index=True)
    category = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    eligibility = db.Column(db.Text, nullable=True)
    education_pathway_id = db.Column(
        db.Integer, db.ForeignKey("education_pathways.id", ondelete="SET NULL"), nullable=True
    )
    duration = db.Column(db.String(100), nullable=True)
    state_applicability = db.Column(db.JSON, nullable=True)
    source_reference = db.Column(db.Text, nullable=True)
    source_name = db.Column(db.String(150), nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    last_verified_date = db.Column(db.Date, nullable=True)
    applicable_conditions = db.Column(db.Text, nullable=True)
    verification_status = db.Column(db.String(30), nullable=False, default="indicative")
    last_updated = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    required_skills = db.relationship(
        "CareerRequiredSkill",
        backref="career",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    opportunities = db.relationship(
        "CareerOpportunity",
        backref="career",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    interests = db.relationship("Interest", secondary=career_interests, backref="careers", lazy="selectin")
    strengths = db.relationship("Strength", secondary=career_strengths, backref="careers", lazy="selectin")
    courses = db.relationship("Course", backref="career", cascade="all, delete-orphan", passive_deletes=True)
    resources = db.relationship("LearningResource", backref="career", cascade="all, delete-orphan", passive_deletes=True)
    recommendations = db.relationship("Recommendation", backref="career")
    skill_gap_reports = db.relationship("SkillGapReport", backref="career")
    roadmaps = db.relationship("LearningRoadmap", backref="career")

    def required_skill_names(self) -> list[str]:
        return [link.skill.name for link in self.required_skills if link.skill]

    def interest_names(self) -> list[str]:
        return [interest.name for interest in self.interests]

    def strength_names(self) -> list[str]:
        return [strength.name for strength in self.strengths]

    def to_dict(self, include_details: bool = True) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "category": self.category,
            "description": self.description,
            "education_pathway_id": self.education_pathway_id,
            "education_pathway": self.pathway.name if self.pathway else None,
            "is_active": self.is_active,
            "duration": self.duration,
            "verification_status": self.verification_status,
            "verification_label": verification_label(self.verification_status),
            "verification_note": verification_note(self.verification_status),
            "state_applicability": self.state_applicability,
            **source_metadata(self),
        }
        if include_details:
            data.update(
                {
                    "eligibility": self.eligibility,
                    "required_skills": [
                        {
                            "name": link.skill.name if link.skill else None,
                            "importance": link.importance,
                            "priority": link.priority,
                        }
                        for link in self.required_skills
                    ],
                    "career_opportunities": [item.title for item in self.opportunities],
                    "related_interests": self.interest_names(),
                    "related_strengths": self.strength_names(),
                    "learning_resources": [
                        {"title": item.title, "url": item.url, "provider": item.provider}
                        for item in self.resources[:8]
                    ],
                    "source_reference": self.source_reference,
                    "last_updated": self.last_updated.isoformat() if self.last_updated else None,
                }
            )
        return data


class Course(TimestampMixin, db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    education_pathway_id = db.Column(
        db.Integer, db.ForeignKey("education_pathways.id", ondelete="SET NULL"), nullable=True
    )
    category = db.Column(db.String(100), nullable=True, index=True)
    description = db.Column(db.Text, nullable=True)
    eligibility = db.Column(db.Text, nullable=True)
    duration = db.Column(db.String(100), nullable=True)
    state_applicability = db.Column(db.JSON, nullable=True)
    source_reference = db.Column(db.Text, nullable=True)
    source_name = db.Column(db.String(150), nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    last_verified_date = db.Column(db.Date, nullable=True)
    applicable_conditions = db.Column(db.Text, nullable=True)
    verification_status = db.Column(db.String(30), nullable=False, default="indicative")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "career_id": self.career_id,
            "is_active": self.is_active,
            "education_pathway_id": self.education_pathway_id,
            "education_pathway": self.pathway.name if self.pathway else None,
            "category": self.category,
            "description": self.description,
            "eligibility": self.eligibility,
            "duration": self.duration,
            "state_applicability": self.state_applicability,
            "source_reference": self.source_reference,
            "verification_status": self.verification_status,
            "verification_label": verification_label(self.verification_status),
            "verification_note": verification_note(self.verification_status),
            **source_metadata(self),
        }


class CareerRequiredSkill(TimestampMixin, db.Model):
    __tablename__ = "career_required_skills"

    id = db.Column(db.Integer, primary_key=True)
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_id = db.Column(
        db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    importance = db.Column(db.String(20), nullable=False, default="important")
    priority = db.Column(db.Integer, nullable=False, default=5)

    skill = db.relationship("Skill", backref="career_links")

    __table_args__ = (
        db.UniqueConstraint("career_id", "skill_id", name="uq_career_skill"),
        db.CheckConstraint(
            "importance IN ('core', 'important', 'helpful')", name="ck_career_skill_importance"
        ),
    )


class CareerOpportunity(TimestampMixin, db.Model):
    __tablename__ = "career_opportunities"

    id = db.Column(db.Integer, primary_key=True)
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "description": self.description}


class LearningResource(TimestampMixin, db.Model):
    __tablename__ = "learning_resources"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    provider = db.Column(db.String(150), nullable=True)
    url = db.Column(db.String(500), nullable=True)
    resource_type = db.Column(db.String(60), nullable=True)
    skill_id = db.Column(
        db.Integer, db.ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True
    )
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    duration_hours = db.Column(db.Integer, nullable=True)
    cost_type = db.Column(db.String(40), nullable=True)
    language = db.Column(db.String(60), nullable=True, default="English")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    source_reference = db.Column(db.Text, nullable=True)
    source_name = db.Column(db.String(150), nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    last_verified_date = db.Column(db.Date, nullable=True)
    applicable_conditions = db.Column(db.Text, nullable=True)
    verification_status = db.Column(db.String(30), nullable=False, default="indicative")

    skill = db.relationship("Skill", backref="resources")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "provider": self.provider,
            "url": self.url,
            "resource_type": self.resource_type,
            "skill_id": self.skill_id,
            "career_id": self.career_id,
            "duration_hours": self.duration_hours,
            "cost_type": self.cost_type,
            "language": self.language,
            "is_active": self.is_active,
            "source_reference": self.source_reference,
            "verification_status": self.verification_status,
            "verification_label": verification_label(self.verification_status),
            "verification_note": verification_note(self.verification_status),
            **source_metadata(self),
        }
