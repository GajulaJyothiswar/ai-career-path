"""SQLAlchemy model registry.

Importing this package guarantees that every table is attached to ``db.metadata``
before migrations are generated or ``db.create_all()`` is called.
"""

from .base import (
    TimestampMixin,
    career_interests,
    career_strengths,
    student_interests,
    student_strengths,
    utcnow,
    verification_label,
    verification_note,
)
from .career import (
    Career,
    CareerOpportunity,
    CareerRequiredSkill,
    Course,
    EducationPathway,
    LearningResource,
    Skill,
)
from .institution import (
    VALID_MEMBERSHIP_ROLES,
    VALID_MEMBERSHIP_STATUSES,
    Institution,
    InstitutionMembership,
)
from .learning import GuidanceNote, LearningRoadmap, RoadmapTask
from .profile import (
    CounsellorProfile,
    Interest,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSkill,
    Strength,
)
from .recommendation import DatasetVersion, Recommendation, SkillGapReport, StudentFeedback
from .system import ActivityLog, EmailVerificationOTP, PasswordResetToken, RateLimitCounter
from .user import User, VALID_ROLES

__all__ = [
    "ActivityLog",
    "Career",
    "CareerOpportunity",
    "CareerRequiredSkill",
    "CounsellorProfile",
    "Course",
    "DatasetVersion",
    "EducationPathway",
    "EmailVerificationOTP",
    "GuidanceNote",
    "Institution",
    "InstitutionMembership",
    "Interest",
    "LearningResource",
    "LearningRoadmap",
    "PasswordResetToken",
    "RateLimitCounter",
    "Recommendation",
    "RoadmapTask",
    "Skill",
    "SkillGapReport",
    "StudentCounsellorAssignment",
    "StudentFeedback",
    "StudentProfile",
    "StudentSkill",
    "Strength",
    "TimestampMixin",
    "User",
    "VALID_MEMBERSHIP_ROLES",
    "VALID_MEMBERSHIP_STATUSES",
    "VALID_ROLES",
    "career_interests",
    "career_strengths",
    "student_interests",
    "student_strengths",
    "utcnow",
    "verification_label",
    "verification_note",
]
