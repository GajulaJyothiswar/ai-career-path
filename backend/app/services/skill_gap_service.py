"""Transparent skill-gap analysis against the indicative career catalogue."""

from __future__ import annotations

from app.extensions import db
from app.models import LearningResource, SkillGapReport
from app.services.auth_service import log_activity

IMPORTANCE_WEIGHT = {"core": 3, "important": 2, "helpful": 1}
IMPORTANCE_ORDER = {"core": 0, "important": 1, "helpful": 2}
SUGGESTED_PROFICIENCY = {"core": "advanced", "important": "intermediate", "helpful": "beginner"}
PROFICIENCY_ORDER = {"beginner": 0, "intermediate": 1, "advanced": 2}


def _why_needed(importance: str) -> str:
    return {
        "core": "Core skills appear in most entry routes for this path; build these first.",
        "important": "Important skills strengthen your readiness for this path after the core basics.",
        "helpful": "Helpful skills add useful depth but can be learned alongside the main route.",
    }.get(importance, "This skill is listed in the indicative catalogue requirements.")


def _proficiency_step(current: str | None, target: str) -> str | None:
    if current is None:
        return None
    if PROFICIENCY_ORDER.get(current, 0) >= PROFICIENCY_ORDER[target]:
        return None
    return f"Move from {current} to {target} with a small practical task."


def _normalise(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _resource_dict(resource: LearningResource) -> dict:
    data = resource.to_dict()
    data["verification_note"] = "Indicative resource — verify content, cost and availability before use."
    return data


def _recommended_resources(career, missing_names: list[str]) -> list[dict]:
    results: list[dict] = []
    seen: set[int] = set()
    normalised_missing = {_normalise(name) for name in missing_names}

    ordered = sorted(
        [resource for resource in career.resources if resource.is_active],
        key=lambda resource: (
            0 if _normalise(resource.title) in normalised_missing else 1,
            resource.duration_hours or 999,
        ),
    )
    for resource in ordered:
        if resource.id not in seen:
            results.append(_resource_dict(resource))
            seen.add(resource.id)

    if missing_names:
        linked = (
            LearningResource.query.filter(
                LearningResource.is_active.is_(True),
                LearningResource.skill_id.isnot(None),
            )
            .order_by(LearningResource.duration_hours)
            .all()
        )
        for resource in linked:
            if resource.skill and _normalise(resource.skill.name) in normalised_missing:
                if resource.id not in seen:
                    results.append(_resource_dict(resource))
                    seen.add(resource.id)

    return results[:8]


def analyse_skill_gap(profile, career, persist: bool = True) -> tuple[SkillGapReport | None, dict]:
    """Compare self-reported skills with a career's required skills.

    The coverage score is a transparent weighted percentage: core = 3,
    important = 2, helpful = 1. It is not an ML prediction or a guarantee of
    eligibility.
    """
    student_skills = {
        _normalise(item.skill.name): item
        for item in profile.student_skills
        if item.skill
    }

    matching: list[dict] = []
    missing: list[dict] = []
    priorities: list[dict] = []
    total_weight = 0
    matched_weight = 0

    links = sorted(
        career.required_skills,
        key=lambda link: (link.priority, IMPORTANCE_ORDER.get(link.importance, 9)),
    )
    for link in links:
        if not link.skill:
            continue
        name = link.skill.name
        weight = IMPORTANCE_WEIGHT.get(link.importance, 1)
        total_weight += weight
        owned = student_skills.get(_normalise(name))
        suggested = SUGGESTED_PROFICIENCY.get(link.importance, "beginner")
        if owned:
            matched_weight += weight
            matching.append(
                {
                    "name": name,
                    "importance": link.importance,
                    "priority": link.priority,
                    "proficiency": owned.proficiency,
                    "suggested_proficiency": suggested,
                    "next_step": _proficiency_step(owned.proficiency, suggested),
                    "why_needed": _why_needed(link.importance),
                }
            )
        else:
            item = {
                "name": name,
                "importance": link.importance,
                "priority": link.priority,
                "weight": weight,
                "suggested_proficiency": suggested,
                "why_needed": _why_needed(link.importance),
                "suggestion": f"Build a working understanding of {name} through a short course or guided practice.",
                "next_step": f"Build a working understanding of {name} through a short course or guided practice.",
            }
            missing.append(item)
            priorities.append(item)

    coverage = round(matched_weight / total_weight * 100, 1) if total_weight else 0.0
    resources = _recommended_resources(career, [item["name"] for item in missing])
    data = {
        "career": career.to_dict(include_details=False),
        "matching_skills": matching,
        "missing_skills": [
            {key: value for key, value in item.items() if key != "weight"} for item in missing
        ],
        "coverage_score": coverage,
        "score_type": "weighted_skill_coverage",
        "method": (
            "Self-reported skills compared with indicative catalogue requirements "
            "(core=3/advanced, important=2/intermediate, helpful=1/beginner)."
        ),
        "priorities": priorities,
        "recommended_resources": resources,
        "caveat": "This is a guidance estimate, not an eligibility decision. Verify requirements with the institution or employer.",
    }

    report = SkillGapReport.query.filter_by(
        student_profile_id=profile.id, career_id=career.id
    ).first()
    if persist:
        if report is None:
            report = SkillGapReport(student_profile_id=profile.id, career_id=career.id)
            db.session.add(report)
        report.matching_skills = data["matching_skills"]
        report.missing_skills = data["missing_skills"]
        report.coverage_score = coverage
        report.priorities = priorities
        report.recommended_resources = resources
        log_activity(
            profile.user_id,
            "skill_gap_analysed",
            {"career_id": career.id, "coverage_score": coverage},
        )
        db.session.commit()
    return report, data
