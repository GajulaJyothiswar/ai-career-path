"""Recommendations, skill-gap reports, consented feedback and dataset versions."""

from __future__ import annotations

from app.extensions import db

from .base import TimestampMixin


class Recommendation(TimestampMixin, db.Model):
    __tablename__ = "recommendations"

    id = db.Column(db.Integer, primary_key=True)
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_version_id = db.Column(
        db.Integer, db.ForeignKey("dataset_versions.id", ondelete="SET NULL"), nullable=True
    )

    # `compatibility_score` is a transparent rule+ML blending score, NOT a calibrated
    # probability. `ml_probability` is only populated when a calibrated estimator is used.
    compatibility_score = db.Column(db.Float, nullable=False)
    rule_score = db.Column(db.Float, nullable=False)
    ml_score = db.Column(db.Float, nullable=True)
    ml_probability = db.Column(db.Float, nullable=True)

    match_reasons = db.Column(db.JSON, nullable=False, default=list)
    alternative_careers = db.Column(db.JSON, nullable=False, default=list)
    required_qualifications = db.Column(db.JSON, nullable=False, default=list)
    skills_needed = db.Column(db.JSON, nullable=False, default=list)
    score_breakdown = db.Column(db.JSON, nullable=True)
    explanation_inputs = db.Column(db.JSON, nullable=True)
    model_version = db.Column(db.String(80), nullable=True)
    is_saved = db.Column(db.Boolean, nullable=False, default=False)

    feedback = db.relationship(
        "StudentFeedback", backref="recommendation", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "compatibility_score >= 0 AND compatibility_score <= 100",
            name="ck_recommendation_score",
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "career": self.career.to_dict(include_details=False) if self.career else None,
            "compatibility_score": round(self.compatibility_score, 1),
            "score_type": "compatibility_score",
            "rule_score": round(self.rule_score, 1) if self.rule_score is not None else None,
            "ml_score": round(self.ml_score, 1) if self.ml_score is not None else None,
            "ml_probability": self.ml_probability,
            "match_reasons": self.match_reasons,
            "alternative_careers": self.alternative_careers,
            "required_qualifications": self.required_qualifications,
            "skills_needed": self.skills_needed,
            "score_breakdown": self.score_breakdown,
            "explanation_inputs": self.explanation_inputs,
            "model_version": self.model_version,
            "is_saved": self.is_saved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SkillGapReport(TimestampMixin, db.Model):
    __tablename__ = "skill_gap_reports"

    id = db.Column(db.Integer, primary_key=True)
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    matching_skills = db.Column(db.JSON, nullable=False, default=list)
    missing_skills = db.Column(db.JSON, nullable=False, default=list)
    coverage_score = db.Column(db.Float, nullable=False, default=0)
    priorities = db.Column(db.JSON, nullable=False, default=list)
    recommended_resources = db.Column(db.JSON, nullable=False, default=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "career": self.career.to_dict(include_details=False) if self.career else None,
            "matching_skills": self.matching_skills,
            "missing_skills": self.missing_skills,
            "coverage_score": round(self.coverage_score, 1),
            "priorities": self.priorities,
            "recommended_resources": self.recommended_resources,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class StudentFeedback(TimestampMixin, db.Model):
    __tablename__ = "student_feedback"

    id = db.Column(db.Integer, primary_key=True)
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recommendation_id = db.Column(
        db.Integer, db.ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True
    )
    career_id = db.Column(
        db.Integer, db.ForeignKey("careers.id", ondelete="SET NULL"), nullable=True
    )
    was_useful = db.Column(db.Boolean, nullable=True)
    rating = db.Column(db.Integer, nullable=True)
    comment = db.Column(db.Text, nullable=True)
    consent_given = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        db.CheckConstraint("rating IS NULL OR (rating >= 1 AND rating <= 5)", name="ck_feedback_rating"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "career_id": self.career_id,
            "was_useful": self.was_useful,
            "rating": self.rating,
            "comment": self.comment,
            "consent_given": self.consent_given,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DatasetVersion(TimestampMixin, db.Model):
    __tablename__ = "dataset_versions"

    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.String(60), nullable=False, unique=True, index=True)
    description = db.Column(db.Text, nullable=True)
    sample_count = db.Column(db.Integer, nullable=False, default=0)
    metrics = db.Column(db.JSON, nullable=True)
    model_path = db.Column(db.String(300), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "version": self.version,
            "description": self.description,
            "sample_count": self.sample_count,
            "metrics": self.metrics,
            "model_path": self.model_path,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
