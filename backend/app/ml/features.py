"""Shared feature encoding for training and inference."""

from __future__ import annotations


def vector_from_profile(profile: dict) -> dict:
    """Convert a student profile dictionary into the model's sparse feature dict.

    Feature keys must stay identical to those generated in ``ml.dataset``.
    """
    vector: dict[str, float] = {}

    for name in profile.get("interests") or []:
        if isinstance(name, str) and name.strip():
            vector[f"interest={name.strip()}"] = 1.0

    for name in profile.get("strengths") or []:
        if isinstance(name, str) and name.strip():
            vector[f"strength={name.strip()}"] = 1.0

    for item in profile.get("skills") or []:
        name = item if isinstance(item, str) else item.get("name") if isinstance(item, dict) else None
        if isinstance(name, str) and name.strip():
            vector[f"skill={name.strip()}"] = 1.0

    percentage = profile.get("tenth_percentage")
    if percentage is not None:
        try:
            vector["percentage"] = float(percentage) / 100.0
        except (TypeError, ValueError):
            pass

    preference = profile.get("learning_preference")
    if preference:
        vector[f"pref={preference}"] = 1.0

    return vector
