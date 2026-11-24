"""Validated admin CRUD for the indicative career catalogue.

All functions in this module validate before mutating and commit exactly once
per successful operation. Existing public catalogue shapes are preserved; new
fields are added only in an additive way so student/ML behaviour is unchanged.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func

from app.data.options import INTERESTS, STATES_AND_UTS, STRENGTHS
from app.extensions import db
from app.models import (
    Career,
    CareerOpportunity,
    CareerRequiredSkill,
    Course,
    EducationPathway,
    Interest,
    LearningResource,
    RoadmapTask,
    Skill,
    Strength,
)
from app.services.auth_service import log_activity
from app.utils.errors import ApiError
from app.utils.validators import (
    as_bool,
    clean_text,
    validate_choice,
    validate_non_negative_int,
    validate_optional_date,
    validate_slug,
    validate_source_reference,
    validate_state_applicability,
    validate_url,
)

VERIFICATION_STATUSES = {"indicative", "verified"}
IMPORTANCE_CHOICES = {"core", "important", "helpful"}
SOURCE_TEXT_LIMITS = {"source_name": 150, "applicable_conditions": 2000}


def _get_or_404(model, object_id: int):
    item = db.session.get(model, object_id)
    if item is None:
        raise ApiError(f"{model.__name__} not found.", 404, "not_found")
    return item


def _text(payload: dict, key: str, max_length: int, *, required: bool = False, default=None):
    if key not in payload:
        return default
    return clean_text(payload.get(key), key, max_length, required=required)


def _flag(payload: dict, key: str, default: bool) -> bool:
    if key not in payload:
        return default
    return as_bool(payload.get(key), default)


def _reference(payload: dict, key: str, model, *, optional: bool = True):
    if key not in payload or payload.get(key) in (None, ""):
        if optional:
            return None
        raise ApiError(f"{key} is required.", 400, "validation_error")
    try:
        value = int(payload[key])
    except (TypeError, ValueError):
        raise ApiError(f"{key} must be a valid id.", 400, "validation_error")
    if db.session.get(model, value) is None:
        raise ApiError(f"{model.__name__} not found.", 404, "not_found")
    return value


def _name_list(payload: dict, key: str, *, max_length: int = 180, allowed=None, max_items: int = 20):
    """Validate a comma-separated string or list of short catalogue names."""
    if key not in payload:
        return None
    raw = payload.get(key)
    if raw in (None, ""):
        return []
    if isinstance(raw, str):
        values = [part for part in raw.replace("\n", ",").replace("|", ",").split(",")]
    elif isinstance(raw, (list, tuple)):
        values = list(raw)
    else:
        raise ApiError(f"{key} must be a list or comma-separated text.", 400, "validation_error")

    items: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = clean_text(value, key, max_length, required=True)
        normalised = text.lower()
        if normalised in seen:
            continue
        seen.add(normalised)
        items.append(text)

    if allowed is not None:
        known = {name.lower(): name for name in allowed}
        unknown = [name for name in items if name.lower() not in known]
        if unknown:
            raise ApiError(
                f"Unsupported {key}: {', '.join(unknown)}. Choose from the configured questionnaire options.",
                400,
                "validation_error",
            )
        items = [known[name.lower()] for name in items]
    if len(items) > max_items:
        raise ApiError(f"{key} cannot contain more than {max_items} entries.", 400, "validation_error")
    return items


def _ensure_unique(model, field, value: str, exclude_id: int | None = None) -> None:
    query = db.session.query(model).filter(func.lower(getattr(model, field)) == value.lower())
    if exclude_id is not None:
        query = query.filter(model.id != exclude_id)
    if query.first():
        raise ApiError(f"A {model.__name__.lower()} with this {field} already exists.", 409, "duplicate")


def _verification(payload: dict, current_status: str | None, current_source: str | None) -> tuple[str, str | None]:
    status = validate_choice(
        payload.get("verification_status"), VERIFICATION_STATUSES, "verification_status", current_status or "indicative"
    )
    source = validate_source_reference(
        payload.get("source_reference", current_source), status, current_source
    )
    return status, source


def _source_metadata_values(payload: dict) -> dict:
    """Validate optional source metadata before any catalogue row is changed."""
    values: dict = {}
    if "source_name" in payload:
        values["source_name"] = _text(payload, "source_name", SOURCE_TEXT_LIMITS["source_name"])
    if "source_url" in payload:
        values["source_url"] = validate_url(payload.get("source_url"), "source_url")
    if "last_verified_date" in payload:
        values["last_verified_date"] = validate_optional_date(
            payload.get("last_verified_date"), "last_verified_date"
        )
    if "applicable_conditions" in payload:
        values["applicable_conditions"] = _text(
            payload, "applicable_conditions", SOURCE_TEXT_LIMITS["applicable_conditions"]
        )
    return values


def _apply_source_metadata(item, payload: dict) -> None:
    for key, value in _source_metadata_values(payload).items():
        setattr(item, key, value)


def _commit_and_log(user_id: int, action: str, details: dict) -> None:
    db.session.commit()
    log_activity(user_id, action, details)


def catalogue_options() -> dict:
    """Return form options and current records for the admin catalogue UI."""
    return {
        "states": STATES_AND_UTS,
        "verification_statuses": sorted(VERIFICATION_STATUSES),
        "importance_choices": sorted(IMPORTANCE_CHOICES),
        "interest_names": list(INTERESTS),
        "strength_names": list(STRENGTHS),
        "pathways": [item.to_dict() for item in EducationPathway.query.order_by(EducationPathway.name).all()],
        "careers": [item.to_dict(include_details=True) for item in Career.query.order_by(Career.name).all()],
        "courses": [item.to_dict() for item in Course.query.order_by(Course.name).all()],
        "skills": [item.to_dict() for item in Skill.query.order_by(Skill.name).all()],
        "resources": [item.to_dict() for item in LearningResource.query.order_by(LearningResource.title).all()],
    }


# ---------------------------------------------------------------------------
# Education pathways
# ---------------------------------------------------------------------------
def create_pathway(payload: dict, user_id: int) -> EducationPathway:
    name = _text(payload, "name", 150, required=True)
    category = _text(payload, "category", 80, required=True)
    _ensure_unique(EducationPathway, "name", name)
    status, source = _verification(payload, "indicative", None)
    item = EducationPathway(
        name=name,
        category=category,
        description=_text(payload, "description", 2000),
        typical_duration=_text(payload, "typical_duration", 80),
        eligibility=_text(payload, "eligibility", 2000),
        state_applicability=validate_state_applicability(payload.get("state_applicability")),
        source_reference=source,
        verification_status=status,
        is_active=_flag(payload, "is_active", True),
        **_source_metadata_values(payload),
    )
    db.session.add(item)
    db.session.flush()
    _commit_and_log(user_id, "catalogue_pathway_created", {"pathway_id": item.id})
    return item


def update_pathway(item: EducationPathway, payload: dict, user_id: int) -> EducationPathway:
    if "name" in payload:
        name = _text(payload, "name", 150, required=True)
        _ensure_unique(EducationPathway, "name", name, item.id)
        item.name = name
    if "category" in payload:
        item.category = _text(payload, "category", 80, required=True)
    for key, length in (("description", 2000), ("typical_duration", 80), ("eligibility", 2000)):
        if key in payload:
            setattr(item, key, _text(payload, key, length))
    if "state_applicability" in payload:
        item.state_applicability = validate_state_applicability(payload.get("state_applicability"))
    item.verification_status, item.source_reference = _verification(
        payload, item.verification_status, item.source_reference
    )
    if "is_active" in payload:
        item.is_active = _flag(payload, "is_active", item.is_active)
    _apply_source_metadata(item, payload)
    _commit_and_log(user_id, "catalogue_pathway_updated", {"pathway_id": item.id})
    return item


def delete_pathway(item: EducationPathway, user_id: int) -> None:
    if item.careers or item.courses:
        raise ApiError(
            "This pathway is still linked to careers or courses. Reassign or delete those records first.",
            409,
            "catalogue_in_use",
        )
    db.session.delete(item)
    _commit_and_log(user_id, "catalogue_pathway_deleted", {"pathway_id": item.id})


def _apply_career_scoring_fields(item: Career, payload: dict) -> None:
    """Keep the catalogue fields used by rule scoring editable by admins."""
    interests = _name_list(payload, "related_interests", max_length=120, allowed=INTERESTS)
    if interests is not None:
        resolved = []
        for name in interests:
            row = Interest.query.filter_by(name=name).first()
            if row is None:
                row = Interest(name=name, is_active=True)
                db.session.add(row)
                db.session.flush()
            resolved.append(row)
        item.interests = resolved

    strengths = _name_list(payload, "related_strengths", max_length=120, allowed=STRENGTHS)
    if strengths is not None:
        resolved = []
        for name in strengths:
            row = Strength.query.filter_by(name=name).first()
            if row is None:
                row = Strength(name=name, is_active=True)
                db.session.add(row)
                db.session.flush()
            resolved.append(row)
        item.strengths = resolved

    opportunities = _name_list(payload, "career_opportunities", max_length=180)
    if opportunities is not None:
        item.opportunities.clear()
        for title in opportunities:
            item.opportunities.append(CareerOpportunity(career_id=item.id, title=title))


# ---------------------------------------------------------------------------
# Careers
# ---------------------------------------------------------------------------
def create_career(payload: dict, user_id: int) -> Career:
    name = _text(payload, "name", 180, required=True)
    slug = validate_slug(payload.get("slug"))
    category = _text(payload, "category", 100, required=True)
    _ensure_unique(Career, "name", name)
    _ensure_unique(Career, "slug", slug)
    status, source = _verification(payload, "indicative", None)
    item = Career(
        name=name,
        slug=slug,
        category=category,
        description=_text(payload, "description", 2000),
        eligibility=_text(payload, "eligibility", 4000),
        education_pathway_id=_reference(payload, "education_pathway_id", EducationPathway),
        duration=_text(payload, "duration", 100),
        state_applicability=validate_state_applicability(payload.get("state_applicability")),
        source_reference=source,
        verification_status=status,
        is_active=_flag(payload, "is_active", True),
        last_updated=date.today(),
        **_source_metadata_values(payload),
    )
    db.session.add(item)
    db.session.flush()
    _apply_career_scoring_fields(item, payload)
    _commit_and_log(user_id, "catalogue_career_created", {"career_id": item.id})
    return item


def update_career(item: Career, payload: dict, user_id: int) -> Career:
    if "name" in payload:
        name = _text(payload, "name", 180, required=True)
        _ensure_unique(Career, "name", name, item.id)
        item.name = name
    if "slug" in payload:
        slug = validate_slug(payload.get("slug"))
        _ensure_unique(Career, "slug", slug, item.id)
        item.slug = slug
    if "category" in payload:
        item.category = _text(payload, "category", 100, required=True)
    for key, length in (("description", 2000), ("eligibility", 4000), ("duration", 100)):
        if key in payload:
            setattr(item, key, _text(payload, key, length))
    if "education_pathway_id" in payload:
        item.education_pathway_id = _reference(payload, "education_pathway_id", EducationPathway)
    if "state_applicability" in payload:
        item.state_applicability = validate_state_applicability(payload.get("state_applicability"))
    item.verification_status, item.source_reference = _verification(
        payload, item.verification_status, item.source_reference
    )
    if "is_active" in payload:
        item.is_active = _flag(payload, "is_active", item.is_active)
    _apply_source_metadata(item, payload)
    _apply_career_scoring_fields(item, payload)
    item.last_updated = date.today()
    _commit_and_log(user_id, "career_updated", {"career_id": item.id})
    return item


def delete_career(item: Career, user_id: int) -> None:
    if item.recommendations or item.skill_gap_reports or item.roadmaps:
        raise ApiError(
            "This career has student history. Deactivate it instead of deleting it.",
            409,
            "catalogue_in_use",
        )
    db.session.delete(item)
    _commit_and_log(user_id, "catalogue_career_deleted", {"career_id": item.id})


def update_eligibility(item: Career, payload: dict, user_id: int) -> Career:
    """Update only the eligibility/source fields for a career."""
    allowed = {
        "eligibility", "state_applicability", "source_reference", "verification_status",
        "duration", "source_name", "source_url", "last_verified_date", "applicable_conditions",
    }
    unsupported = set(payload) - allowed
    if unsupported:
        raise ApiError(f"Unsupported eligibility field(s): {', '.join(sorted(unsupported))}.", 400, "validation_error")
    if "eligibility" in payload:
        item.eligibility = _text(payload, "eligibility", 4000)
    if "duration" in payload:
        item.duration = _text(payload, "duration", 100)
    if "state_applicability" in payload:
        item.state_applicability = validate_state_applicability(payload.get("state_applicability"))
    item.verification_status, item.source_reference = _verification(
        payload, item.verification_status, item.source_reference
    )
    _apply_source_metadata(item, payload)
    item.last_updated = date.today()
    _commit_and_log(user_id, "career_eligibility_updated", {"career_id": item.id})
    return item


def required_skill_dict(link: CareerRequiredSkill) -> dict:
    return {
        "id": link.id,
        "skill_id": link.skill_id,
        "name": link.skill.name if link.skill else None,
        "importance": link.importance,
        "priority": link.priority,
    }


def set_required_skills(item: Career, payload, user_id: int) -> list[dict]:
    """Replace a career's required skills with the validated supplied list."""
    if not isinstance(payload, list):
        raise ApiError("required_skills must be a list.", 400, "validation_error")

    desired: dict[int, tuple[str, int]] = {}
    for entry in payload:
        if not isinstance(entry, dict):
            raise ApiError("Each required skill must be an object.", 400, "validation_error")
        skill_id = entry.get("skill_id")
        if skill_id in (None, ""):
            name = _text(entry, "name", 120, required=True)
            existing = Skill.query.filter(func.lower(Skill.name) == name.lower()).first()
            if existing:
                skill_id = existing.id
            else:
                skill = Skill(name=name)
                db.session.add(skill)
                db.session.flush()
                skill_id = skill.id
        else:
            skill_id = _reference(entry, "skill_id", Skill, optional=False)
        if skill_id in desired:
            raise ApiError("A career cannot list the same skill twice.", 400, "validation_error")
        importance = validate_choice(
            entry.get("importance"), IMPORTANCE_CHOICES, "importance", "important"
        )
        priority = validate_non_negative_int(entry.get("priority"), "priority", 5)
        if not priority:
            priority = 5
        desired[skill_id] = (importance, priority)

    existing_links = {link.skill_id: link for link in item.required_skills}
    for skill_id, link in existing_links.items():
        if skill_id not in desired:
            db.session.delete(link)
    for skill_id, (importance, priority) in desired.items():
        link = existing_links.get(skill_id)
        if link is None:
            link = CareerRequiredSkill(career_id=item.id, skill_id=skill_id)
            db.session.add(link)
            item.required_skills.append(link)
        link.importance = importance
        link.priority = priority

    item.last_updated = date.today()
    _commit_and_log(user_id, "career_required_skills_updated", {"career_id": item.id, "count": len(desired)})
    return [required_skill_dict(link) for link in sorted(item.required_skills, key=lambda link: (link.priority, link.skill_id))]


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------
def create_course(payload: dict, user_id: int) -> Course:
    name = _text(payload, "name", 180, required=True)
    _ensure_unique(Course, "name", name)
    status, source = _verification(payload, "indicative", None)
    item = Course(
        name=name,
        career_id=_reference(payload, "career_id", Career),
        education_pathway_id=_reference(payload, "education_pathway_id", EducationPathway),
        category=_text(payload, "category", 100),
        description=_text(payload, "description", 2000),
        eligibility=_text(payload, "eligibility", 4000),
        duration=_text(payload, "duration", 100),
        state_applicability=validate_state_applicability(payload.get("state_applicability")),
        source_reference=source,
        verification_status=status,
        is_active=_flag(payload, "is_active", True),
        **_source_metadata_values(payload),
    )
    db.session.add(item)
    db.session.flush()
    _commit_and_log(user_id, "catalogue_course_created", {"course_id": item.id})
    return item


def update_course(item: Course, payload: dict, user_id: int) -> Course:
    if "name" in payload:
        name = _text(payload, "name", 180, required=True)
        _ensure_unique(Course, "name", name, item.id)
        item.name = name
    for key, length in (("category", 100), ("description", 2000), ("eligibility", 4000), ("duration", 100)):
        if key in payload:
            setattr(item, key, _text(payload, key, length))
    for key, model in (("career_id", Career), ("education_pathway_id", EducationPathway)):
        if key in payload:
            setattr(item, key, _reference(payload, key, model))
    if "state_applicability" in payload:
        item.state_applicability = validate_state_applicability(payload.get("state_applicability"))
    item.verification_status, item.source_reference = _verification(
        payload, item.verification_status, item.source_reference
    )
    if "is_active" in payload:
        item.is_active = _flag(payload, "is_active", item.is_active)
    _apply_source_metadata(item, payload)
    _commit_and_log(user_id, "catalogue_course_updated", {"course_id": item.id})
    return item


def delete_course(item: Course, user_id: int) -> None:
    db.session.delete(item)
    _commit_and_log(user_id, "catalogue_course_deleted", {"course_id": item.id})


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------
def create_skill(payload: dict, user_id: int) -> Skill:
    name = _text(payload, "name", 120, required=True)
    _ensure_unique(Skill, "name", name)
    item = Skill(
        name=name,
        category=_text(payload, "category", 80),
        description=_text(payload, "description", 2000),
    )
    db.session.add(item)
    db.session.flush()
    _commit_and_log(user_id, "catalogue_skill_created", {"skill_id": item.id})
    return item


def update_skill(item: Skill, payload: dict, user_id: int) -> Skill:
    if "name" in payload:
        name = _text(payload, "name", 120, required=True)
        _ensure_unique(Skill, "name", name, item.id)
        item.name = name
    for key, length in (("category", 80), ("description", 2000)):
        if key in payload:
            setattr(item, key, _text(payload, key, length))
    _commit_and_log(user_id, "catalogue_skill_updated", {"skill_id": item.id})
    return item


def delete_skill(item: Skill, user_id: int) -> None:
    if item.career_links or item.resources or item.student_skills:
        raise ApiError(
            "This skill is still referenced by a career, resource or student. Remove those links first.",
            409,
            "catalogue_in_use",
        )
    db.session.delete(item)
    _commit_and_log(user_id, "catalogue_skill_deleted", {"skill_id": item.id})


# ---------------------------------------------------------------------------
# Learning resources
# ---------------------------------------------------------------------------
def create_resource(payload: dict, user_id: int) -> LearningResource:
    title = _text(payload, "title", 200, required=True)
    status, source = _verification(payload, "indicative", None)
    item = LearningResource(
        title=title,
        provider=_text(payload, "provider", 150),
        url=validate_url(payload.get("url")),
        resource_type=_text(payload, "resource_type", 60),
        skill_id=_reference(payload, "skill_id", Skill),
        career_id=_reference(payload, "career_id", Career),
        duration_hours=validate_non_negative_int(payload.get("duration_hours"), "duration_hours"),
        cost_type=_text(payload, "cost_type", 40),
        language=_text(payload, "language", 60) or "English",
        is_active=_flag(payload, "is_active", True),
        source_reference=source,
        verification_status=status,
        **_source_metadata_values(payload),
    )
    db.session.add(item)
    db.session.flush()
    _commit_and_log(user_id, "catalogue_resource_created", {"resource_id": item.id})
    return item


def update_resource(item: LearningResource, payload: dict, user_id: int) -> LearningResource:
    if "title" in payload:
        item.title = _text(payload, "title", 200, required=True)
    for key, length in (("provider", 150), ("resource_type", 60), ("cost_type", 40), ("language", 60)):
        if key in payload:
            setattr(item, key, _text(payload, key, length))
    if "url" in payload:
        item.url = validate_url(payload.get("url"), max_length=500)
    for key, model in (("skill_id", Skill), ("career_id", Career)):
        if key in payload:
            setattr(item, key, _reference(payload, key, model))
    if "duration_hours" in payload:
        item.duration_hours = validate_non_negative_int(payload.get("duration_hours"), "duration_hours")
    item.verification_status, item.source_reference = _verification(
        payload, item.verification_status, item.source_reference
    )
    if "is_active" in payload:
        item.is_active = _flag(payload, "is_active", item.is_active)
    _apply_source_metadata(item, payload)
    _commit_and_log(user_id, "catalogue_resource_updated", {"resource_id": item.id})
    return item


def delete_resource(item: LearningResource, user_id: int) -> None:
    linked_tasks = RoadmapTask.query.filter_by(resource_id=item.id).count()
    db.session.delete(item)
    _commit_and_log(
        user_id,
        "catalogue_resource_deleted",
        {"resource_id": item.id, "unlinked_tasks": linked_tasks},
    )
