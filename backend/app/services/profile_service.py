"""Validation and persistence helpers for student profile data."""

from __future__ import annotations

from app.data.options import (
    BUDGET_PREFERENCES,
    CAREER_GOALS,
    EDUCATION_BOARDS,
    HIGHER_EDUCATION_INTEREST,
    LANGUAGES,
    LEARNING_PREFERENCES,
    SCHOOL_TYPES,
    STATES_AND_UTS,
    STREAMS,
    STUDY_DURATIONS,
    STUDY_LOCATIONS,
    SUBJECTS,
)
from app.extensions import db
from app.models import Interest, Skill, StudentProfile, StudentSkill, Strength
from app.utils.errors import ApiError
from app.utils.validators import as_bool
from sqlalchemy.exc import IntegrityError

from .reference_service import ensure_reference_data

# Optional fields are validated when supplied, never made compulsory.
ALLOWED_VALUES = {
    "state": set(STATES_AND_UTS),
    "preferred_language": set(LANGUAGES),
    "education_board": set(EDUCATION_BOARDS),
    "school_type": set(SCHOOL_TYPES),
    "preferred_stream": set(STREAMS),
    "learning_preference": {item["value"] for item in LEARNING_PREFERENCES},
    "higher_education_interest": set(HIGHER_EDUCATION_INTEREST),
    "preferred_study_duration": set(STUDY_DURATIONS),
    "budget_preference": set(BUDGET_PREFERENCES),
    "preferred_study_location": set(STUDY_LOCATIONS),
}

PROFILE_FIELDS = {
    "age": "age",
    "state": "state",
    "district": "district",
    "preferred_language": "preferred_language",
    "tenth_percentage": "tenth_percentage",
    "education_board": "education_board",
    "school_type": "school_type",
    "preferred_stream": "preferred_stream",
    "marksheet_note": "marksheet_note",
    "additional_interests": "additional_interests",
    "learning_preference": "learning_preference",
    "higher_education_interest": "higher_education_interest",
    "preferred_study_duration": "preferred_study_duration",
    "budget_preference": "budget_preference",
    "preferred_study_location": "preferred_study_location",
    "willing_to_relocate": "willing_to_relocate",
}


def get_or_create_profile(user) -> StudentProfile:
    """Return the user's student profile, creating it when absent.

    ``StudentProfile(user=user)`` must not be used here. For an already
    persistent user, that constructor pre-populates the reverse relationship
    without adding the transient child to the session; the later assignment to
    ``user.student_profile`` is then a no-op and the row is never inserted.

    Build the profile from ``user_id`` instead, add it to the session explicitly,
    and commit. A concurrent request can win the insert race, so an
    ``IntegrityError`` is resolved by reloading the existing profile rather
    than failing the request.
    """

    profile = user.student_profile
    if profile is not None:
        return profile

    user_id = user.id
    profile = StudentProfile(user_id=user_id)
    db.session.add(profile)
    user.student_profile = profile

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = StudentProfile.query.filter_by(user_id=user_id).first()
        if existing is None:
            raise
        db.session.refresh(user)
        user.student_profile = existing
        profile = existing

    return profile


def _clean_string(value, field: str, max_length: int = 150):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(f"{field} must be text.", 400, "validation_error")
    value = value.strip()
    if len(value) > max_length:
        raise ApiError(f"{field} must be at most {max_length} characters.", 400, "validation_error")
    return value or None


def _relocation_value(value):
    """Translate the UI's Yes/No/Maybe choice into the stored tri-state value."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        answer = value.strip().lower()
        if answer == "maybe":
            return None
        if answer in {"yes", "true", "1", "on"}:
            return True
        if answer in {"no", "false", "0", "off"}:
            return False
        raise ApiError("Willing to relocate must be Yes, No or Maybe.", 400, "validation_error")
    return as_bool(value)


def _explicit_bool(value, field: str) -> bool:
    """Require a real boolean for an explicit consent-style answer."""
    if not isinstance(value, bool):
        raise ApiError(f"{field} must be true or false.", 400, "validation_error")
    return value


def _optional_choices(value, field: str, allowed: set[str], max_items: int = 8) -> list[str]:
    """Validate a short optional list of curated choices."""
    if value is None or value == "":
        return []
    if not isinstance(value, (list, tuple)):
        raise ApiError(f"{field} must be a list of choices.", 400, "validation_error")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ApiError(f"{field} contains an invalid choice.", 400, "validation_error")
        text = item.strip()
        if text not in allowed:
            raise ApiError(f"Please choose valid {field.replace('_', ' ')}.", 400, "validation_error")
        if text not in items:
            items.append(text)
    if len(items) > max_items:
        raise ApiError(f"{field} cannot contain more than {max_items} choices.", 400, "validation_error")
    return items


def apply_profile_fields(profile: StudentProfile, payload: dict) -> None:
    """Validate the full payload before applying any change to the profile."""
    updates = {}

    if "age" in payload and payload["age"] not in (None, ""):
        try:
            age = int(payload["age"])
        except (TypeError, ValueError):
            raise ApiError("Age must be a number.", 400, "validation_error")
        if not 10 <= age <= 100:
            raise ApiError("Age must be between 10 and 100.", 400, "validation_error")
        updates["age"] = age

    if "tenth_percentage" in payload and payload["tenth_percentage"] not in (None, ""):
        try:
            percentage = float(payload["tenth_percentage"])
        except (TypeError, ValueError):
            raise ApiError("Class 10 percentage must be a number.", 400, "validation_error")
        if not 0 <= percentage <= 100:
            raise ApiError("Class 10 percentage must be between 0 and 100.", 400, "validation_error")
        updates["tenth_percentage"] = round(percentage, 2)

    if "preferred_subjects" in payload:
        updates["preferred_subjects"] = _optional_choices(
            payload["preferred_subjects"], "preferred_subjects", set(SUBJECTS)
        )
    if "career_goals" in payload:
        updates["career_goals"] = _optional_choices(
            payload["career_goals"], "career_goals", set(CAREER_GOALS)
        )
    if "marksheet_upload_consent" in payload:
        updates["marksheet_upload_consent"] = _explicit_bool(
            payload["marksheet_upload_consent"], "marksheet_upload_consent"
        )

    for key, column in PROFILE_FIELDS.items():
        if key in ("age", "tenth_percentage") or key not in payload:
            continue
        if key == "willing_to_relocate":
            updates[column] = _relocation_value(payload[key])
            continue

        max_length = 500 if key in {"additional_interests", "marksheet_note"} else 150
        value = _clean_string(payload[key], key, max_length)
        if key in ALLOWED_VALUES and value is not None and value not in ALLOWED_VALUES[key]:
            raise ApiError(f"Please choose a valid {key.replace('_', ' ')}.", 400, "validation_error")
        updates[column] = value

    for column, value in updates.items():
        setattr(profile, column, value)


def sync_named_entities(profile: StudentProfile, names, model, relation_name: str, category: str) -> None:
    if names is None:
        return
    if not isinstance(names, list):
        raise ApiError("Expected a list of selections.", 400, "validation_error")

    cleaned = []
    for name in names:
        if not isinstance(name, str) or not name.strip():
            continue
        name = name.strip()[:120]
        if name not in cleaned:
            cleaned.append(name)

    records = []
    for name in cleaned:
        record = model.query.filter_by(name=name).first()
        if record is None:
            record = model(name=name, category=category, is_active=True)
            db.session.add(record)
        records.append(record)
    db.session.flush()
    setattr(profile, relation_name, records)


def sync_skills(profile: StudentProfile, items) -> None:
    """Accept a list of skill names or {name, proficiency} objects."""
    if items is None:
        return
    if not isinstance(items, list):
        raise ApiError("Skills must be provided as a list.", 400, "validation_error")

    desired: dict[str, str] = {}
    for item in items:
        if isinstance(item, str):
            name, proficiency = item, "beginner"
        elif isinstance(item, dict):
            name = item.get("name")
            proficiency = item.get("proficiency", "beginner")
        else:
            raise ApiError("Each skill must be a name or an object.", 400, "validation_error")
        if not isinstance(name, str) or not name.strip():
            continue
        name = name.strip()[:120]
        proficiency = str(proficiency or "beginner").lower()
        if proficiency not in {"beginner", "intermediate", "advanced"}:
            raise ApiError("Proficiency must be beginner, intermediate or advanced.", 400, "validation_error")
        desired[name] = proficiency

    existing = {item.skill.name: item for item in profile.student_skills if item.skill}
    for name, proficiency in desired.items():
        skill = Skill.query.filter_by(name=name).first()
        if skill is None:
            skill = Skill(name=name, category="skill")
            db.session.add(skill)
            db.session.flush()
        if name in existing:
            existing[name].proficiency = proficiency
        else:
            db.session.add(
                StudentSkill(
                    student_profile_id=profile.id,
                    skill_id=skill.id,
                    proficiency=proficiency,
                    source="self-reported",
                )
            )

    for name, item in existing.items():
        if name not in desired:
            db.session.delete(item)


def apply_questionnaire(profile: StudentProfile, payload: dict, finalise: bool = False) -> StudentProfile:
    ensure_reference_data()
    apply_profile_fields(profile, payload)
    sync_named_entities(profile, payload.get("interests"), Interest, "interests", "interest")
    sync_named_entities(profile, payload.get("strengths"), Strength, "strengths", "strength")
    sync_skills(profile, payload.get("skills"))

    if finalise:
        # Only Class 10 percentage is required. Every other section is optional
        # guidance input; empty selections simply produce a more cautious match.
        if profile.tenth_percentage is None:
            raise ApiError("Class 10 percentage is required.", 400, "validation_error")
        profile.onboarding_completed = True

    profile.profile_completion = profile.completion_percent()
    db.session.commit()
    return profile
