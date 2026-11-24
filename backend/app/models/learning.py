"""Personalised learning roadmaps, tasks and counsellor guidance notes."""

from __future__ import annotations

from app.extensions import db

from .base import TimestampMixin


class LearningRoadmap(TimestampMixin, db.Model):
    __tablename__ = "learning_roadmaps"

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
    counsellor_profile_id = db.Column(
        db.Integer, db.ForeignKey("counsellor_profiles.id", ondelete="SET NULL"), nullable=True
    )
    status = db.Column(db.String(30), nullable=False, default="active")
    review_note = db.Column(db.Text, nullable=True)

    tasks = db.relationship(
        "RoadmapTask",
        backref="roadmap",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
        order_by="RoadmapTask.order_index",
    )

    __table_args__ = (
        db.UniqueConstraint("student_profile_id", "career_id", name="uq_student_career_roadmap"),
    )

    @property
    def progress_percent(self) -> int:
        if not self.tasks:
            return 0
        done = sum(1 for task in self.tasks if task.status == "completed")
        return round(done / len(self.tasks) * 100)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "career": self.career.to_dict(include_details=False) if self.career else None,
            "status": self.status,
            "review_note": self.review_note,
            "progress_percent": self.progress_percent,
            "counsellor_id": self.counsellor_profile_id,
            "tasks": [task.to_dict() for task in self.tasks],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class RoadmapTask(TimestampMixin, db.Model):
    __tablename__ = "roadmap_tasks"

    id = db.Column(db.Integer, primary_key=True)
    roadmap_id = db.Column(
        db.Integer, db.ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage = db.Column(db.Integer, nullable=False, default=1)
    order_index = db.Column(db.Integer, nullable=False, default=0)
    title = db.Column(db.String(220), nullable=False)
    description = db.Column(db.Text, nullable=True)
    skill_id = db.Column(
        db.Integer, db.ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    resource_id = db.Column(
        db.Integer, db.ForeignKey("learning_resources.id", ondelete="SET NULL"), nullable=True
    )
    estimated_duration = db.Column(db.String(80), nullable=True)
    priority = db.Column(db.String(20), nullable=False, default="medium")
    task_kind = db.Column(
        db.String(30), nullable=False, default="practice", server_default="practice"
    )
    status = db.Column(db.String(20), nullable=False, default="pending")
    counsellor_notes = db.Column(db.Text, nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    skill = db.relationship("Skill", backref="roadmap_tasks")
    resource = db.relationship("LearningResource", backref="roadmap_tasks")

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name="ck_roadmap_task_status",
        ),
        db.CheckConstraint(
            "priority IN ('high', 'medium', 'low')", name="ck_roadmap_task_priority"
        ),
        db.CheckConstraint(
            "task_kind IN ('milestone', 'practice', 'project', 'resource', 'review')",
            name="ck_roadmap_task_kind",
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "stage": self.stage,
            "order_index": self.order_index,
            "title": self.title,
            "description": self.description,
            "skill": self.skill.name if self.skill else None,
            "resource": self.resource.to_dict() if self.resource else None,
            "estimated_duration": self.estimated_duration,
            "priority": self.priority,
            "task_kind": self.task_kind,
            "status": self.status,
            "counsellor_notes": self.counsellor_notes,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class GuidanceNote(TimestampMixin, db.Model):
    __tablename__ = "guidance_notes"

    id = db.Column(db.Integer, primary_key=True)
    counsellor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("counsellor_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    roadmap_id = db.Column(
        db.Integer, db.ForeignKey("learning_roadmaps.id", ondelete="SET NULL"), nullable=True
    )
    note = db.Column(db.Text, nullable=False)
    # Optimistic concurrency token: every accepted edit or delete increments it.
    version = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    roadmap = db.relationship("LearningRoadmap", backref="guidance_notes")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "note": self.note,
            "version": self.version,
            "counsellor_name": self.counsellor.user.full_name if self.counsellor and self.counsellor.user else None,
            "roadmap_id": self.roadmap_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
