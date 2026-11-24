"""Student and counsellor profile data, including questionnaire answers."""

from __future__ import annotations

from sqlalchemy import false as sa_false

from app.extensions import db

from .base import TimestampMixin, student_interests, student_strengths


class StudentProfile(TimestampMixin, db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    # Step 1: personal information
    age = db.Column(db.Integer, nullable=True)
    state = db.Column(db.String(120), nullable=True, index=True)
    district = db.Column(db.String(120), nullable=True)
    preferred_language = db.Column(db.String(60), nullable=False, default="English")

    # Step 2: academic information (only the total percentage is required)
    tenth_percentage = db.Column(db.Numeric(5, 2), nullable=True)
    education_board = db.Column(db.String(120), nullable=True, index=True)
    school_type = db.Column(db.String(80), nullable=True)
    preferred_subjects = db.Column(db.JSON, nullable=True)
    preferred_stream = db.Column(db.String(80), nullable=True)
    career_goals = db.Column(db.JSON, nullable=True)
    # No file is uploaded or stored. This records the student's explicit choice
    # and an optional note only.
    marksheet_upload_consent = db.Column(db.Boolean, nullable=False, default=False, server_default=sa_false())
    marksheet_note = db.Column(db.Text, nullable=True)

    # Step 4-6: interests, strengths and skills are stored via associations/tables.
    additional_interests = db.Column(db.Text, nullable=True)

    # Step 6: preferences
    learning_preference = db.Column(db.String(40), nullable=True)
    higher_education_interest = db.Column(db.String(40), nullable=True)
    preferred_study_duration = db.Column(db.String(60), nullable=True)
    budget_preference = db.Column(db.String(60), nullable=True)
    preferred_study_location = db.Column(db.String(120), nullable=True)
    willing_to_relocate = db.Column(db.Boolean, nullable=True)

    profile_completion = db.Column(db.Integer, nullable=False, default=0)
    onboarding_completed = db.Column(db.Boolean, nullable=False, default=False)

    interests = db.relationship(
        "Interest", secondary=student_interests, backref="students", lazy="selectin"
    )
    strengths = db.relationship(
        "Strength", secondary=student_strengths, backref="students", lazy="selectin"
    )
    student_skills = db.relationship(
        "StudentSkill",
        backref="student",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )
    recommendations = db.relationship(
        "Recommendation", backref="student", cascade="all, delete-orphan", passive_deletes=True
    )
    skill_gap_reports = db.relationship(
        "SkillGapReport", backref="student", cascade="all, delete-orphan", passive_deletes=True
    )
    roadmaps = db.relationship(
        "LearningRoadmap", backref="student", cascade="all, delete-orphan", passive_deletes=True
    )
    guidance_notes = db.relationship(
        "GuidanceNote", backref="student", cascade="all, delete-orphan", passive_deletes=True
    )
    feedback = db.relationship(
        "StudentFeedback", backref="student", cascade="all, delete-orphan", passive_deletes=True
    )
    counsellor_assignments = db.relationship(
        "StudentCounsellorAssignment",
        backref="student",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        db.CheckConstraint(
            "tenth_percentage IS NULL OR (tenth_percentage >= 0 AND tenth_percentage <= 100)",
            name="ck_student_percentage",
        ),
        db.CheckConstraint(
            "age IS NULL OR (age >= 10 AND age <= 100)", name="ck_student_age"
        ),
    )

    @property
    def skill_names(self) -> list[str]:
        return [item.skill.name for item in self.student_skills if item.skill]

    @property
    def interest_names(self) -> list[str]:
        return [interest.name for interest in self.interests]

    @property
    def strength_names(self) -> list[str]:
        return [strength.name for strength in self.strengths]

    def completion_percent(self) -> int:
        """Simple, transparent profile-completion calculation."""
        fields = [
            self.age is not None,
            bool(self.state),
            bool(self.district),
            bool(self.education_board),
            self.tenth_percentage is not None,
            bool(self.interests),
            bool(self.strengths),
            bool(self.student_skills),
            bool(self.learning_preference),
        ]
        return round(sum(1 for value in fields if value) / len(fields) * 100)

    def missing_guidance_fields(self) -> list[str]:
        """Optional inputs that would make explanations more specific."""
        missing = []
        if not self.preferred_subjects:
            missing.append("preferred_subjects")
        if not self.preferred_stream:
            missing.append("preferred_stream")
        if not self.career_goals:
            missing.append("career_goals")
        if not self.interests:
            missing.append("interests")
        if not self.strengths:
            missing.append("strengths")
        if not self.student_skills:
            missing.append("skills")
        return missing

    def to_dict(self, include_user: bool = False) -> dict:
        data = {
            "id": self.id,
            "age": self.age,
            "state": self.state,
            "district": self.district,
            "preferred_language": self.preferred_language,
            "tenth_percentage": float(self.tenth_percentage) if self.tenth_percentage else None,
            "education_board": self.education_board,
            "school_type": self.school_type,
            "preferred_subjects": self.preferred_subjects or [],
            "preferred_stream": self.preferred_stream,
            "career_goals": self.career_goals or [],
            "marksheet_upload_consent": bool(self.marksheet_upload_consent),
            "marksheet_note": self.marksheet_note,
            "missing_guidance_fields": self.missing_guidance_fields(),
            "additional_interests": self.additional_interests,
            "learning_preference": self.learning_preference,
            "higher_education_interest": self.higher_education_interest,
            "preferred_study_duration": self.preferred_study_duration,
            "budget_preference": self.budget_preference,
            "preferred_study_location": self.preferred_study_location,
            "willing_to_relocate": self.willing_to_relocate,
            "interests": self.interest_names,
            "strengths": self.strength_names,
            "skills": self.skill_names,
            "profile_completion": self.profile_completion or self.completion_percent(),
            "onboarding_completed": self.onboarding_completed,
        }
        if include_user and self.user:
            data["full_name"] = self.user.full_name
            data["email"] = self.user.email
        return data


class CounsellorProfile(TimestampMixin, db.Model):
    __tablename__ = "counsellor_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    specialization = db.Column(db.String(150), nullable=True)
    qualifications = db.Column(db.Text, nullable=True)
    bio = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    assignments = db.relationship(
        "StudentCounsellorAssignment",
        backref="counsellor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    guidance_notes = db.relationship(
        "GuidanceNote", backref="counsellor", cascade="all, delete-orphan", passive_deletes=True
    )
    roadmaps = db.relationship("LearningRoadmap", backref="counsellor")

    def to_dict(self, include_user: bool = False) -> dict:
        data = {
            "id": self.id,
            "specialization": self.specialization,
            "qualifications": self.qualifications,
            "bio": self.bio,
            "is_active": self.is_active,
        }
        if include_user and self.user:
            data["full_name"] = self.user.full_name
            data["email"] = self.user.email
        return data


class StudentCounsellorAssignment(TimestampMixin, db.Model):
    __tablename__ = "student_counsellor_assignments"

    id = db.Column(db.Integer, primary_key=True)
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    counsellor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("counsellor_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        db.UniqueConstraint(
            "student_profile_id", "counsellor_profile_id", name="uq_student_counsellor"
        ),
    )


class Interest(TimestampMixin, db.Model):
    __tablename__ = "interests"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True, index=True)
    category = db.Column(db.String(80), nullable=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
        }


class Strength(TimestampMixin, db.Model):
    __tablename__ = "strengths"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True, index=True)
    category = db.Column(db.String(80), nullable=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
        }


class StudentSkill(TimestampMixin, db.Model):
    __tablename__ = "student_skills"

    id = db.Column(db.Integer, primary_key=True)
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    skill_id = db.Column(
        db.Integer, db.ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proficiency = db.Column(db.String(30), nullable=False, default="beginner")
    source = db.Column(db.String(40), nullable=False, default="self-reported")

    skill = db.relationship("Skill", backref="student_skills")

    __table_args__ = (
        db.UniqueConstraint("student_profile_id", "skill_id", name="uq_student_skill"),
        db.CheckConstraint(
            "proficiency IN ('beginner', 'intermediate', 'advanced')",
            name="ck_student_skill_proficiency",
        ),
    )
