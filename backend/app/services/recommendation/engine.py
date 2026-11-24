"""Hybrid recommendation engine combining transparent rules and calibrated ML."""

from __future__ import annotations

from app.extensions import db
from app.ml.features import vector_from_profile
from app.ml.predict import predict_probabilities
from app.models import Career, DatasetVersion, Recommendation
from app.services.auth_service import log_activity

from .rules import score_career

RULE_WEIGHT = 0.65
ML_WEIGHT = 0.35


def profile_to_dict(profile) -> dict:
    data = profile.to_dict()
    data["state"] = profile.state
    return data


def _active_dataset_version_id():
    version = DatasetVersion.query.filter_by(is_active=True).order_by(DatasetVersion.created_at.desc()).first()
    return version.id if version else None


def _model_reason(probability: float) -> str:
    """Explain the model's input in plain language without overstating it."""
    if probability >= 0.6:
        strength = "a relatively strong match in the curated sample"
    elif probability >= 0.3:
        strength = "a moderate match in the curated sample"
    else:
        strength = "a smaller match in the curated sample"
    return (
        f"The trained model gave this career {strength}: its calibrated model "
        f"probability is {probability:.1%} within the curated training distribution. "
        "This is one input to your compatibility score, not a chance of admission or success."
    )


def _explanation_inputs(profile_dict: dict) -> dict:
    """Record which profile signals fed the transparent rule score.

    This is an explanation of inputs, not a claim about real-world accuracy.
    """
    labels = {
        "tenth_percentage": "Class 10 percentage",
        "education_board": "Education board",
        "state": "State",
        "preferred_subjects": "Preferred subjects",
        "preferred_stream": "Preferred stream",
        "career_goals": "Career goals",
        "interests": "Interests",
        "strengths": "Strengths",
        "skills": "Existing skills",
        "learning_preference": "Learning preference",
    }
    used: list[str] = []
    missing: list[str] = []
    for key, label in labels.items():
        value = profile_dict.get(key)
        if value in (None, "", [], ()):
            missing.append(label)
        else:
            used.append(label)

    rich_signals = sum(
        bool(profile_dict.get(key))
        for key in (
            "preferred_subjects", "preferred_stream", "career_goals",
            "interests", "strengths", "skills", "learning_preference",
        )
    )
    sufficiency = "limited" if rich_signals <= 1 else "partial" if rich_signals < 4 else "rich"
    return {
        "used": used,
        "missing": missing,
        "data_sufficiency": sufficiency,
        "note": (
            "Rule points come only from the profile fields listed as used. "
            "Missing fields reduce specificity; they are never guessed."
        ),
    }


def _limited_data_reason(explanation_inputs: dict) -> str | None:
    if explanation_inputs["data_sufficiency"] != "limited":
        return None
    return (
        "Only limited profile information was supplied, so this shortlist relies mainly on "
        "indicative catalogue themes and your Class 10 result. Add optional subjects, stream, "
        "goals, interests, strengths or skills for a more specific explanation."
    )


def _score_breakdown(rule: dict, ml_score: float | None) -> dict:
    if ml_score is None:
        return {
            "scoring_mode": "rules_only",
            "rule_components": rule["components"],
            "rule_total": rule["score"],
            "weights_applied": {"rules": 1.0, "ml": 0.0},
            "rule_contribution": rule["score"],
            "ml_contribution": 0.0,
        }
    return {
        "scoring_mode": "hybrid",
        "rule_components": rule["components"],
        "rule_total": rule["score"],
        "weights_applied": {"rules": RULE_WEIGHT, "ml": ML_WEIGHT},
        "rule_contribution": round(RULE_WEIGHT * rule["score"], 1),
        "ml_contribution": round(ML_WEIGHT * ml_score, 1),
    }


def generate_recommendations(profile, limit: int = 6) -> tuple[list[Recommendation], bool]:
    """Generate, rank and persist recommendations. Returns (records, ml_available)."""
    profile_dict = profile_to_dict(profile)
    explanation_inputs = _explanation_inputs(profile_dict)
    limited_data_reason = _limited_data_reason(explanation_inputs)
    careers = Career.query.filter_by(is_active=True).all()
    if not careers:
        return [], False

    vector = vector_from_profile(profile_dict)
    raw_probabilities = predict_probabilities([vector]) or {}
    ml_probabilities = {
        slug: float(probability)
        for slug, probability in raw_probabilities.items()
        if isinstance(probability, (int, float)) and 0.0 <= float(probability) <= 1.0
    }
    # A loaded artefact alone is not enough: report hybrid scoring only when at
    # least one active career actually receives a usable probability.
    ml_available = any(career.slug in ml_probabilities for career in careers)

    ranked = []
    for career in careers:
        rule = score_career(profile_dict, career)
        probability = ml_probabilities.get(career.slug)
        ml_score = round(probability * 100, 1) if probability is not None else None
        compatibility = (
            round(RULE_WEIGHT * rule["score"] + ML_WEIGHT * ml_score, 1)
            if ml_score is not None
            else rule["score"]
        )

        reasons = list(rule["reasons"][:5])
        if limited_data_reason:
            reasons.append(limited_data_reason)
        if probability is not None:
            reasons.append(_model_reason(probability))

        ranked.append(
            {
                "career": career,
                "career_id": career.id,
                "compatibility": compatibility,
                "rule_score": rule["score"],
                "ml_score": ml_score,
                "ml_probability": probability,
                "reasons": reasons,
                "required_qualifications": [
                    career.eligibility or "Indicative eligibility — verify with the institution.",
                    f"Education pathway: {career.pathway.name if career.pathway else career.category}",
                ],
                "skills_needed": career.required_skill_names(),
                "score_breakdown": _score_breakdown(rule, ml_score),
            }
        )

    ranked.sort(key=lambda item: item["compatibility"], reverse=True)
    top = ranked[:limit]

    alternatives = [
        {
            "career": item["career"].name,
            "slug": item["career"].slug,
            "compatibility_score": item["compatibility"],
        }
        for item in ranked[limit : limit + 4]
    ]

    # Keep history only for records the student explicitly saved.
    Recommendation.query.filter_by(student_profile_id=profile.id, is_saved=False).delete(
        synchronize_session=False
    )

    dataset_version_id = _active_dataset_version_id()
    records = []
    for item in top:
        record = Recommendation(
            student_profile_id=profile.id,
            career_id=item["career_id"],
            dataset_version_id=dataset_version_id,
            compatibility_score=item["compatibility"],
            rule_score=item["rule_score"],
            ml_score=item["ml_score"],
            ml_probability=item["ml_probability"],
            match_reasons=item["reasons"],
            alternative_careers=alternatives,
            required_qualifications=item["required_qualifications"],
            skills_needed=item["skills_needed"],
            score_breakdown=item["score_breakdown"],
            explanation_inputs=explanation_inputs,
            model_version=(
                "hybrid-rules+ml-v1" if item["ml_probability"] is not None else "rules-only-v1"
            ),
            is_saved=False,
        )
        db.session.add(record)
        records.append(record)

    log_activity(profile.user_id, "recommendations_generated", {"count": len(records), "ml_used": ml_available})
    db.session.commit()
    return records, ml_available
