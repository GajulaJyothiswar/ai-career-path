"""Dedicated unit tests for the hybrid recommendation and learning services.

These tests exercise the real rule/ML composition, catalogue, skill-gap and
roadmap functions. ML branches use deterministic monkeypatches where needed so
tests never retrain or overwrite the production model artifacts, and no test
invents or asserts real-world model accuracy.
"""

from __future__ import annotations

import copy

import pytest

from app.extensions import db
from app.ml.dataset import build_training_data
from app.ml.features import vector_from_profile
from app.models import (
    Career,
    LearningRoadmap,
    Recommendation,
    SkillGapReport,
    StudentProfile,
    User,
)
from app.seeds.seed_careers import seed_careers
from app.services.recommendation import engine
from app.services.recommendation.rules import academic_points, score_career
from app.services.roadmap_service import generate_roadmap, update_task_status
from app.services.skill_gap_service import analyse_skill_gap

PASSWORD = "StrongPass1!"

BASE_QUESTIONNAIRE = {
    "age": 16,
    "state": "Karnataka",
    "district": "Bengaluru",
    "preferred_language": "English",
    "tenth_percentage": 82.5,
    "education_board": "CBSE",
    "school_type": "Private",
    "interests": ["Computers and Technology", "Mathematics"],
    "strengths": ["Logical thinking", "Problem-solving"],
    "skills": ["Computer basics", "Logical thinking"],
    "learning_preference": "practical",
    "higher_education_interest": "Yes",
    "preferred_study_duration": "2-3 years",
    "budget_preference": "Moderate",
    "preferred_study_location": "Within my state",
    "willing_to_relocate": False,
}


@pytest.fixture()
def seeded_app(app):
    seed_careers()
    return app


def make_profile(client, email: str, **overrides) -> StudentProfile:
    """Create a verified student and complete the questionnaire through the API."""
    registered = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Student",
            "email": email,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    assert registered.status_code == 201
    otp = registered.get_json()["dev_otp"]
    assert client.post("/api/auth/verify-email", json={"email": email, "otp": otp}).status_code == 200
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200

    questionnaire = copy.deepcopy(BASE_QUESTIONNAIRE)
    questionnaire.update(overrides)
    assert client.post("/api/student/questionnaire", json=questionnaire).status_code == 200
    return User.query.filter_by(email=email).one().student_profile


def career_by_slug(slug: str) -> Career:
    return Career.query.filter_by(slug=slug).one()


def test_curated_training_data_is_deterministic_and_features_match_profile():
    first = build_training_data(samples_per_career=2)
    second = build_training_data(samples_per_career=2)
    assert first.features == second.features
    assert first.labels == second.labels
    assert len(first.labels) == 42
    assert "not real outcomes" in first.description

    vector = vector_from_profile(
        {
            "interests": ["Healthcare", " Biology "],
            "strengths": ["Teamwork"],
            "skills": [{"name": "Patient care basics"}, "Laboratory skills", None],
            "tenth_percentage": 72.5,
            "learning_preference": "practical",
        }
    )
    assert vector == {
        "interest=Healthcare": 1.0,
        "interest=Biology": 1.0,
        "strength=Teamwork": 1.0,
        "skill=Patient care basics": 1.0,
        "skill=Laboratory skills": 1.0,
        "percentage": 0.725,
        "pref=practical": 1.0,
    }


@pytest.mark.parametrize(
    ("percentage", "points"), [(None, 4.0), (34.9, 4.0), (40, 7.0), (50, 10.0), (62, 13.0), (75, 15.0)]
)
def test_academic_points_use_indicative_bands(percentage, points):
    score, reason = academic_points(percentage)
    assert score == points
    assert reason
    assert "official" not in reason.lower()


def test_rule_scoring_matches_interests_skills_and_learning_style(seeded_app, client, monkeypatch):
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: None)
    tech = make_profile(
        client,
        "tech@example.com",
        interests=["Computers and Technology", "Mathematics"],
        strengths=["Logical thinking", "Problem-solving"],
        skills=["Programming", "Logical thinking"],
        learning_preference="theoretical",
    )
    health = make_profile(
        client,
        "health@example.com",
        interests=["Healthcare", "Biology"],
        strengths=["Teamwork", "Communication"],
        skills=["Patient care basics", "Communication"],
        learning_preference="practical",
    )

    software = score_career(engine.profile_to_dict(tech), career_by_slug("software-developer"))
    nurse = score_career(engine.profile_to_dict(health), career_by_slug("nurse-assistant"))
    assert "Computers and Technology" in software["matched_interests"]
    assert "Programming" in software["matched_skills"]
    assert "Database knowledge" in software["missing_skills"]
    assert "Healthcare" in nurse["matched_interests"]
    assert "Patient care basics" in nurse["matched_skills"]
    assert nurse["components"]["skills"] > 0
    assert software["score"] > 0 and nurse["score"] > 0
    assert any("interests" in reason and "match" in reason for reason in software["reasons"])


def test_rules_only_recommendations_change_with_profile(seeded_app, client, monkeypatch):
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: None)
    tech = make_profile(client, "tech@example.com")
    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        tech_records, ml_available = engine.generate_recommendations(tech, limit=5)
    assert ml_available is False
    assert len(tech_records) == 5
    assert all(record.model_version == "rules-only-v1" for record in tech_records)
    assert all(record.ml_probability is None for record in tech_records)
    tech_slugs = [record.career.slug for record in tech_records]
    assert "software-developer" in tech_slugs or "data-analyst" in tech_slugs

    client.post("/api/auth/logout")
    health = make_profile(
        client,
        "health@example.com",
        interests=["Healthcare", "Biology"],
        strengths=["Teamwork", "Communication"],
        skills=["Patient care basics", "Communication"],
    )
    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        health_records, ml_available = engine.generate_recommendations(health, limit=5)
    assert ml_available is False
    health_slugs = [record.career.slug for record in health_records]
    assert any(slug in {"nurse-assistant", "pharmacy-technician"} for slug in health_slugs)
    assert health_slugs != tech_slugs


def test_hybrid_ranking_uses_declared_weights_and_explains_model_input(seeded_app, client, monkeypatch):
    probabilities = {career.slug: 0.2 for career in Career.query.all()}
    probabilities["software-developer"] = 0.8
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: probabilities)
    profile = make_profile(client, "hybrid@example.com")
    career = career_by_slug("software-developer")
    rule = score_career(engine.profile_to_dict(profile), career)

    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        records, ml_available = engine.generate_recommendations(profile, limit=6)

    assert ml_available is True
    assert all(record.model_version == "hybrid-rules+ml-v1" for record in records)
    software = next(record for record in records if record.career_id == career.id)
    assert software.ml_probability == 0.8
    assert software.ml_score == 80.0
    expected = round(engine.RULE_WEIGHT * rule["score"] + engine.ML_WEIGHT * 80.0, 1)
    assert software.compatibility_score == expected
    assert records == sorted(records, key=lambda item: item.compatibility_score, reverse=True)
    explanation = [reason for reason in software.match_reasons if "trained model" in reason.lower()]
    assert explanation
    assert "calibrated model probability is 80.0%" in explanation[0]
    assert "curated training distribution" in explanation[0]
    assert "not a chance of admission or success" in explanation[0]
    assert Recommendation.query.filter_by(student_profile_id=profile.id).count() == 6


def test_ranking_falls_back_to_rules_for_careers_missing_from_model_output(seeded_app, client, monkeypatch):
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: {})
    profile = make_profile(client, "fallback@example.com")
    career = career_by_slug("software-developer")
    rule = score_career(engine.profile_to_dict(profile), career)

    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        records, ml_available = engine.generate_recommendations(profile, limit=21)

    # The artifact was available, but no usable per-career probabilities were returned,
    # so the result must be labelled and scored as rules-only.
    assert ml_available is False
    software = next(record for record in records if record.career_id == career.id)
    assert software.compatibility_score == rule["score"]
    assert software.ml_probability is None
    assert software.model_version == "rules-only-v1"
    assert not any("trained model" in reason.lower() for reason in software.match_reasons)


def test_partial_ml_output_labels_each_record_with_the_scoring_actually_used(
    seeded_app, client, monkeypatch
):
    careers = Career.query.filter_by(is_active=True).all()
    only_slug = careers[0].slug
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: {only_slug: 0.5})
    profile = make_profile(client, "partial-ml@example.com")

    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        records, ml_available = engine.generate_recommendations(profile, limit=len(careers))

    assert ml_available is True
    for record in records:
        expected = "hybrid-rules+ml-v1" if record.career.slug == only_slug else "rules-only-v1"
        assert record.model_version == expected
        assert (record.ml_probability is not None) == (record.career.slug == only_slug)


def test_skill_gap_weighted_coverage_is_transparent_and_persists_once(seeded_app, client):
    profile = make_profile(
        client,
        "gap@example.com",
        skills=["Programming", "Database knowledge", "Communication"],
    )
    career = career_by_slug("software-developer")

    with seeded_app.test_request_context("/api/skill-gap/generate", method="POST"):
        report, analysis = analyse_skill_gap(profile, career, persist=False)
    assert report is None
    assert analysis["score_type"] == "weighted_skill_coverage"
    # core 3+3+3, important 2+2, helpful 1 = 14; matched 3+2+1 = 6.
    assert analysis["coverage_score"] == 42.9
    assert {item["name"] for item in analysis["matching_skills"]} == {
        "Programming",
        "Database knowledge",
        "Communication",
    }
    assert {item["name"] for item in analysis["missing_skills"]} == {
        "Problem-solving",
        "Logical thinking",
        "Computer basics",
    }
    assert "not an eligibility decision" in analysis["caveat"]
    assert analysis["recommended_resources"]

    with seeded_app.test_request_context("/api/skill-gap/generate", method="POST"):
        saved_report, saved_analysis = analyse_skill_gap(profile, career, persist=True)
        again, _ = analyse_skill_gap(profile, career, persist=True)
    assert saved_analysis["coverage_score"] == analysis["coverage_score"]
    assert saved_report is not None and again.id == saved_report.id
    assert SkillGapReport.query.filter_by(student_profile_id=profile.id, career_id=career.id).count() == 1


def test_roadmap_generation_is_deterministic_idempotent_and_preserves_progress(seeded_app, client):
    profile = make_profile(client, "roadmap@example.com", skills=["Programming"])
    career = career_by_slug("software-developer")

    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        roadmap, created = generate_roadmap(profile, career)
    assert created is True
    task_ids = [task.id for task in roadmap.tasks]
    assert {task.stage for task in roadmap.tasks} == {1, 2, 3, 4, 5}
    assert any(task.title == "Learn Problem-solving" and task.priority == "high" for task in roadmap.tasks)
    assert any(task.title == "Learn Logical thinking" for task in roadmap.tasks)
    assert all("indicative" in task.estimated_duration for task in roadmap.tasks)

    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        again, created = generate_roadmap(profile, career)
    assert created is False
    assert again.id == roadmap.id
    assert [task.id for task in again.tasks] == task_ids

    first_task = next(task for task in roadmap.tasks if task.stage == 2)
    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        updated = update_task_status(roadmap, first_task.id, "completed")
    assert updated.status == "completed" and updated.completed_at is not None
    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        regenerate, created = generate_roadmap(profile, career)
    assert created is False
    assert next(task for task in regenerate.tasks if task.id == first_task.id).status == "completed"
    assert LearningRoadmap.query.filter_by(student_profile_id=profile.id, career_id=career.id).count() == 1
