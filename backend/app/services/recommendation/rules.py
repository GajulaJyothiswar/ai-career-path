"""Transparent rule-based career matching.

Every point in the score is traceable to a collected profile field. The score is
a *compatibility score*, not an eligibility decision or a probability.
"""

from __future__ import annotations

PRACTICAL_CATEGORIES = {
    "Diploma", "ITI", "Vocational Education", "Skilled Trades",
    "Sports & Fitness", "Agriculture", "Design",
}


def _as_set(values) -> set[str]:
    return {str(value).strip() for value in (values or []) if str(value).strip()}


def _is_practical_category(pathway_category: str | None) -> bool:
    """Recognise compound seeded categories such as 'Professional / Design'."""
    if not pathway_category:
        return False
    tokens = {part.strip() for part in pathway_category.split("/") if part.strip()}
    return bool(tokens & PRACTICAL_CATEGORIES)


def academic_points(percentage) -> tuple[float, str]:
    """Indicative banding only; never presented as an official cutoff."""
    if percentage is None:
        return 4.0, "Class 10 percentage was not provided, so academic alignment is tentative."
    value = float(percentage)
    if value >= 75:
        return 15.0, "Your Class 10 result is in a range where many academic and diploma routes remain open."
    if value >= 60:
        return 13.0, "Your Class 10 result keeps a broad set of academic and skill-based routes open."
    if value >= 45:
        return 10.0, "Your Class 10 result leaves several skill-focused routes open; check specific cut-offs."
    if value >= 35:
        return 7.0, "Skill-focused routes may be worth exploring; confirm individual eligibility rules."
    return 4.0, "Academic alignment is indicative; verify current eligibility rules before planning."


def preference_points(preference: str | None, pathway_category: str | None) -> tuple[float, str]:
    if not preference:
        return 4.0, "Learning preference was not provided."
    if preference == "mixed":
        return 10.0, "You prefer a mix of theory and practice, which suits most pathways."
    practical = _is_practical_category(pathway_category)
    if preference == "practical" and practical:
        return 10.0, "Your hands-on learning preference fits this skill-based pathway."
    if preference == "theoretical" and pathway_category and not practical:
        return 10.0, "Your concept-first learning preference fits this academic pathway."
    return 4.0, "This pathway's learning style may differ from your stated preference."


def score_career(profile: dict, career) -> dict:
    profile_interests = _as_set(profile.get("interests"))
    extra = profile.get("additional_interests")
    if extra:
        profile_interests |= _as_set(str(extra).replace(",", "|").split("|"))

    profile_strengths = _as_set(profile.get("strengths"))
    profile_skills = _as_set(
        [item if isinstance(item, str) else item.get("name") for item in (profile.get("skills") or [])]
    )

    career_interests = _as_set(career.interest_names())
    career_strengths = _as_set(career.strength_names())
    required_skills = _as_set(career.required_skill_names())

    matched_interests = profile_interests & career_interests
    matched_strengths = profile_strengths & career_strengths
    matched_skills = profile_skills & required_skills
    missing_skills = sorted(required_skills - profile_skills)

    interest_points = 30 * (len(matched_interests) / len(career_interests)) if career_interests else 0
    strength_points = 20 * (len(matched_strengths) / len(career_strengths)) if career_strengths else 0
    skill_points = 20 * (len(matched_skills) / len(required_skills)) if required_skills else 0
    ac_points, ac_reason = academic_points(profile.get("tenth_percentage"))
    pref_points, pref_reason = preference_points(
        profile.get("learning_preference"),
        career.pathway.category if career.pathway else career.category,
    )

    applicability = career.state_applicability or []
    state = profile.get("state")
    if "All India" in applicability or not applicability or (state and state in applicability):
        state_points, state_reason = 5.0, "This pathway is listed as broadly applicable across India."
    else:
        state_points, state_reason = 2.0, "Confirm that this pathway is available in your state."

    reasons: list[str] = []
    if matched_interests:
        reasons.append(
            f"Your interests in {', '.join(sorted(matched_interests))} match themes in this pathway."
        )
    if matched_strengths:
        reasons.append(
            f"Your strengths — {', '.join(sorted(matched_strengths))} — support the work involved."
        )
    if matched_skills:
        reasons.append(f"You already have {', '.join(sorted(matched_skills))}.")
    reasons.append(ac_reason)
    reasons.append(pref_reason)
    reasons.append(state_reason)

    score = round(
        interest_points + strength_points + skill_points + ac_points + pref_points + state_points,
        1,
    )
    return {
        "score": min(100.0, score),
        "reasons": reasons,
        "matched_interests": sorted(matched_interests),
        "matched_strengths": sorted(matched_strengths),
        "matched_skills": sorted(matched_skills),
        "missing_skills": missing_skills,
        "components": {
            "interests": round(interest_points, 1),
            "strengths": round(strength_points, 1),
            "skills": round(skill_points, 1),
            "academic_alignment": ac_points,
            "learning_preference": pref_points,
            "state_applicability": state_points,
        },
    }
