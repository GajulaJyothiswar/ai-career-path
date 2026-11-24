"""Deterministic learning-roadmap generation from a career's required skills."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db
from app.models import LearningResource, LearningRoadmap, RoadmapTask
from app.services.auth_service import log_activity

from .skill_gap_service import _normalise, analyse_skill_gap

STAGE_NAMES = {
    1: "Check the route",
    2: "Build core foundations",
    3: "Practise important skills",
    4: "Round out useful skills",
    5: "Review and apply",
}
IMPORTANCE_STAGE = {"core": 2, "important": 3, "helpful": 4}
IMPORTANCE_PRIORITY = {"core": "high", "important": "medium", "helpful": "low"}


def _pick_resource(career, skill_name: str) -> LearningResource | None:
    active = [resource for resource in career.resources if resource.is_active]
    target = _normalise(skill_name)
    for resource in active:
        if resource.skill and _normalise(resource.skill.name) == target:
            return resource
    for resource in active:
        if target and target.split()[0] in _normalise(resource.title):
            return resource
    return active[0] if active else None


def _duration(resource: LearningResource | None) -> str:
    if resource and resource.duration_hours:
        return f"About {resource.duration_hours} hours (indicative)"
    return "2-4 weeks (indicative)"


def _add_task(
    roadmap: LearningRoadmap,
    stage: int,
    order: int,
    title: str,
    description: str,
    priority: str,
    resource: LearningResource | None = None,
    skill_id: int | None = None,
    task_kind: str = "practice",
) -> None:
    db.session.add(
        RoadmapTask(
            roadmap_id=roadmap.id,
            stage=stage,
            order_index=order,
            title=title,
            description=description,
            skill_id=skill_id,
            resource_id=resource.id if resource else None,
            estimated_duration=_duration(resource),
            priority=priority,
            task_kind=task_kind,
            status="pending",
        )
    )


def generate_roadmap(profile, career) -> tuple[LearningRoadmap, bool]:
    """Return the student's roadmap for a career, creating it once.

    Existing roadmaps are returned unchanged so a student's progress is never
    overwritten by regenerating. Returns (roadmap, created).
    """
    existing = LearningRoadmap.query.filter_by(
        student_profile_id=profile.id, career_id=career.id
    ).first()
    if existing:
        return existing, False

    roadmap = LearningRoadmap(
        student_profile_id=profile.id,
        career_id=career.id,
        status="active",
        review_note=(
            "Indicative roadmap generated from catalogue skills and resources. "
            "Confirm the exact eligibility rules and course availability before enrolling."
        ),
    )
    db.session.add(roadmap)
    db.session.flush()

    _add_task(
        roadmap,
        1,
        1,
        "Verify eligibility and course options",
        f"Indicative route: {career.pathway.name if career.pathway else career.category}. "
        f"{career.eligibility or 'Verify requirements with the institution.'}",
        "high",
        task_kind="milestone",
    )

    _, analysis = analyse_skill_gap(profile, career, persist=True)
    matched = {item["name"].lower() for item in analysis["matching_skills"]}

    grouped: dict[int, list[dict]] = {2: [], 3: [], 4: []}
    for priority in analysis["priorities"]:
        stage = IMPORTANCE_STAGE.get(priority["importance"], 4)
        grouped[stage].append(priority)

    order = 2
    for stage in (2, 3, 4):
        for item in grouped[stage]:
            name = item["name"]
            resource = _pick_resource(career, name)
            _add_task(
                roadmap,
                stage,
                order,
                f"Learn {name}",
                (
                    f"{item['suggestion']} "
                    f"{item.get('why_needed', '')} "
                    f"Suggested level: {item.get('suggested_proficiency', 'beginner')}."
                ),
                IMPORTANCE_PRIORITY.get(item["importance"], "low"),
                resource=resource,
                skill_id=next(
                    (link.skill_id for link in career.required_skills if link.skill and link.skill.name == name),
                    None,
                ),
                task_kind="practice",
            )
            order += 1

    # Reinforce every required skill the student already reported, not only
    # 'helpful' ones, so core/important strengths also get an actionable task.
    for link in career.required_skills:
        if link.skill and link.skill.name.lower() in matched:
            _add_task(
                roadmap,
                IMPORTANCE_STAGE.get(link.importance, 4),
                order,
                f"Apply {link.skill.name} in practice",
                "You already reported this skill. Use it in a small real-world task to build confidence.",
                IMPORTANCE_PRIORITY.get(link.importance, "low"),
                resource=_pick_resource(career, link.skill.name),
                skill_id=link.skill_id,
                task_kind="project",
            )
            order += 1

    if not any(grouped.values()):
        _add_task(
            roadmap,
            2,
            order,
            "Review the career's core skill list",
            "You already reported all listed skills. Review the catalogue details and choose a practical project to demonstrate them.",
            "medium",
            task_kind="resource",
        )
        order += 1

    _add_task(
        roadmap,
        5,
        order,
        "Review progress with a counsellor or mentor",
        "Discuss your interests, budget and location preferences before choosing a course or institution.",
        "medium",
        task_kind="review",
    )

    log_activity(profile.user_id, "roadmap_generated", {"career_id": career.id})
    db.session.commit()
    return roadmap, True


def update_task_status(roadmap: LearningRoadmap, task_id: int, status: str) -> RoadmapTask:
    if status not in {"pending", "in_progress", "completed", "skipped"}:
        from app.utils.errors import ApiError

        raise ApiError("Invalid task status.", 400, "validation_error")

    task = next((item for item in roadmap.tasks if item.id == task_id), None)
    if task is None:
        from app.utils.errors import ApiError

        raise ApiError("Task not found in this roadmap.", 404, "not_found")

    task.status = status
    task.completed_at = datetime.now(timezone.utc) if status == "completed" else None
    db.session.commit()
    return task
