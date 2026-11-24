"""Curated training data generation.

The labels are derived from a documented domain mapping between a career and
the interests, strengths and skills it requires. This is *synthetic curated*
data, not real student outcomes and not feedback-derived labels.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from app.data.options import INTERESTS, STRENGTHS
from app.seeds.career_data import CAREERS

SEED = 42
SAMPLES_PER_CAREER = 30

PATHWAY_PREFERENCE = {
    "Diploma": "practical",
    "ITI": "practical",
    "Vocational": "practical",
    "Skilled": "practical",
    "PUC": "theoretical",
    "Professional": "mixed",
    "Business": "mixed",
    "Education": "mixed",
    "Public": "mixed",
    "Sports": "practical",
    "Healthcare": "mixed",
    "Agriculture": "practical",
    "Design": "practical",
}


@dataclass
class TrainingData:
    features: list[dict]
    labels: list[str]
    description: str


def _preference_for(pathway: str, rng: random.Random) -> str:
    for key, value in PATHWAY_PREFERENCE.items():
        if key.lower() in pathway.lower():
            return value if rng.random() < 0.8 else rng.choice(["practical", "theoretical", "mixed"])
    return rng.choice(["practical", "theoretical", "mixed"])


def _sample_extra(pool: list[str], excluded: set[str], rng: random.Random, count: int) -> list[str]:
    candidates = [item for item in pool if item not in excluded]
    rng.shuffle(candidates)
    return candidates[:count]


def build_training_data(samples_per_career: int = SAMPLES_PER_CAREER) -> TrainingData:
    rng = random.Random(SEED)
    features: list[dict] = []
    labels: list[str] = []

    all_skills = sorted({skill for career in CAREERS for skill, _, _ in career["required_skills"]})

    for career in CAREERS:
        base_interests = list(career["interests"])
        base_strengths = list(career["strengths"])
        base_skills = [name for name, _, _ in career["required_skills"]]

        for _ in range(samples_per_career):
            # Core signals define the label; small, controlled noise prevents
            # the model from simply memorising one exact prototype per career.
            interests = list(base_interests)
            if rng.random() < 0.45:
                interests += _sample_extra(INTERESTS, set(interests), rng, rng.randint(1, 2))
            strengths = list(base_strengths)
            if rng.random() < 0.35:
                strengths += _sample_extra(STRENGTHS, set(strengths), rng, 1)

            skill_count = rng.randint(0, len(base_skills))
            skills = rng.sample(base_skills, skill_count)
            if rng.random() < 0.25:
                skills += _sample_extra(all_skills, set(skills), rng, 1)

            percentage = round(min(96, max(38, rng.gauss(72, 12))), 1)
            preference = _preference_for(career["pathway"], rng)

            vector = {}
            for name in set(interests):
                vector[f"interest={name}"] = 1.0
            for name in set(strengths):
                vector[f"strength={name}"] = 1.0
            for name in set(skills):
                vector[f"skill={name}"] = 1.0
            vector["percentage"] = percentage / 100.0
            vector[f"pref={preference}"] = 1.0

            features.append(vector)
            labels.append(career["slug"])

    description = (
        f"Curated synthetic profiles: {len(CAREERS)} career archetypes x "
        f"{samples_per_career} controlled variations = {len(labels)} labelled rows. "
        "Labels reflect the documented career-archetype mapping, not real outcomes."
    )
    return TrainingData(features=features, labels=labels, description=description)
