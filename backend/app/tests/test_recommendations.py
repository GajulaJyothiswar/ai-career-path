"""Career catalogue and hybrid recommendation API tests."""

from __future__ import annotations

import pytest

from app.ml.dataset import build_training_data
from app.ml.features import vector_from_profile
from app.models import Recommendation, StudentFeedback, User
from app.seeds.seed_careers import seed_careers

PASSWORD = "StrongPass1!"


@pytest.fixture()
def seeded_client(client):
    seed_careers()
    return client


def create_student(client, email="student@example.com"):
    registered = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Sharma",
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


QUESTIONNAIRE = {
    "age": 16,
    "state": "Karnataka",
    "district": "Bengaluru",
    "preferred_language": "English",
    "tenth_percentage": 82.5,
    "education_board": "CBSE",
    "school_type": "Private",
    "interests": ["Computers and Technology", "Mathematics"],
    "strengths": ["Logical thinking", "Problem-solving"],
    "skills": [
        {"name": "Communication", "proficiency": "intermediate"},
        {"name": "Logical thinking", "proficiency": "advanced"},
    ],
    "learning_preference": "practical",
    "higher_education_interest": "Yes",
    "preferred_study_duration": "2-3 years",
    "budget_preference": "Moderate",
    "preferred_study_location": "Within my state",
    "willing_to_relocate": False,
}


def test_public_career_catalogue(seeded_client):
    response = seeded_client.get("/api/careers")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] >= 20
    assert "labelled indicative or verified" in payload["source_note"]

    filtered = seeded_client.get("/api/careers?q=software&per_page=5").get_json()
    assert filtered["total"] >= 1
    assert filtered["per_page"] == 5

    detail = seeded_client.get(f"/api/careers/{payload['careers'][0]['slug']}")
    assert detail.status_code == 200
    career = detail.get_json()["career"]
    assert career["verification_status"] == "indicative"
    assert career["verification_label"] == "Indicative"
    assert career["verification_note"].startswith("Indicative guidance only")
    assert "required_skills" in career

    pathways = seeded_client.get("/api/careers/pathways").get_json()
    assert len(pathways["pathways"]) >= 15
    skills = seeded_client.get("/api/careers/skills").get_json()
    assert len(skills["skills"]) >= 10


def test_generate_requires_completed_profile(seeded_client):
    create_student(seeded_client)
    response = seeded_client.post("/api/recommendations/generate")
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "profile_incomplete"


def test_generate_save_and_feedback(seeded_client, app):
    create_student(seeded_client)
    assert seeded_client.post("/api/student/questionnaire", json=QUESTIONNAIRE).status_code == 200

    status = seeded_client.get("/api/recommendations/model-status")
    assert status.status_code == 200
    assert "available" in status.get_json()

    response = seeded_client.post("/api/recommendations/generate?limit=6")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["score_type"] == "compatibility_score"
    assert len(payload["recommendations"]) == 6
    expected_weight = {"rules": 0.65, "ml": 0.35} if payload["ml_used"] else {"rules": 1.0, "ml": 0.0}
    assert payload["weights"] == expected_weight

    first = payload["recommendations"][0]
    assert 0 <= first["compatibility_score"] <= 100
    assert first["match_reasons"]
    assert first["skills_needed"]
    if payload["ml_used"]:
        assert isinstance(first["ml_probability"], float)
        assert 0 <= first["ml_probability"] <= 1
        model_reasons = [
            reason for reason in first["match_reasons"] if "trained model" in reason.lower()
        ]
        assert model_reasons
        assert "ranked this career highly" not in " ".join(first["match_reasons"])
        assert "calibrated model probability" in model_reasons[-1]
        assert "compatibility score" in model_reasons[-1]
    else:
        assert first["ml_probability"] is None

    saved = seeded_client.patch(
        f"/api/recommendations/{first['id']}/save", json={"is_saved": True}
    )
    assert saved.status_code == 200
    assert saved.get_json()["recommendation"]["is_saved"] is True

    listed = seeded_client.get("/api/recommendations").get_json()
    listed_record = next(
        record for record in listed["recommendations"] if record["id"] == first["id"]
    )
    assert listed_record["is_saved"] is True

    denied = seeded_client.post(
        f"/api/recommendations/{first['id']}/feedback",
        json={"was_useful": True, "consent_given": False},
    )
    assert denied.status_code == 400
    assert denied.get_json()["error"]["code"] == "consent_required"

    accepted = seeded_client.post(
        f"/api/recommendations/{first['id']}/feedback",
        json={"was_useful": True, "rating": 5, "comment": "Helpful", "consent_given": True},
    )
    assert accepted.status_code == 200
    assert "recorded for future review" in accepted.get_json()["message"]

    with app.app_context():
        assert StudentFeedback.query.count() == 1
        assert Recommendation.query.count() == 6

    # Regeneration keeps saved recommendations but replaces unsaved ones.
    assert seeded_client.post("/api/recommendations/generate?limit=6").status_code == 200
    with app.app_context():
        assert Recommendation.query.filter_by(is_saved=True).count() == 1
        assert Recommendation.query.count() == 7


def test_feedback_requires_explicit_boolean_consent_for_each_submission(seeded_client, app):
    create_student(seeded_client)
    seeded_client.post("/api/student/questionnaire", json=QUESTIONNAIRE)
    recommendation_id = seeded_client.post(
        "/api/recommendations/generate?limit=3"
    ).get_json()["recommendations"][0]["id"]
    url = f"/api/recommendations/{recommendation_id}/feedback"

    missing = seeded_client.post(url, json={"was_useful": True})
    assert missing.status_code == 400
    assert missing.get_json()["error"]["code"] == "consent_required"

    string_consent = seeded_client.post(url, json={"consent_given": "true"})
    assert string_consent.status_code == 400
    assert string_consent.get_json()["error"]["code"] == "consent_required"

    accepted = seeded_client.post(
        url, json={"consent_given": True, "rating": 4, "comment": "  Useful overview  "}
    )
    assert accepted.status_code == 200
    assert StudentFeedback.query.count() == 1
    stored = StudentFeedback.query.one()
    assert stored.consent_given is True
    assert stored.comment == "Useful overview"

    second_without_consent = seeded_client.post(url, json={"consent_given": False})
    assert second_without_consent.status_code == 400
    assert StudentFeedback.query.count() == 1

    bad_comment = seeded_client.post(
        url, json={"consent_given": True, "comment": "x" * 1001}
    )
    assert bad_comment.status_code == 400
    assert StudentFeedback.query.count() == 1


def test_student_cannot_modify_another_students_recommendation(seeded_client, app):
    create_student(seeded_client, "first@example.com")
    seeded_client.post("/api/student/questionnaire", json=QUESTIONNAIRE)
    generated = seeded_client.post("/api/recommendations/generate").get_json()
    recommendation_id = generated["recommendations"][0]["id"]
    assert seeded_client.post("/api/auth/logout").status_code == 200

    create_student(seeded_client, "second@example.com")
    seeded_client.post("/api/student/questionnaire", json=QUESTIONNAIRE)
    response = seeded_client.patch(f"/api/recommendations/{recommendation_id}/save", json={"is_saved": True})
    assert response.status_code == 404


def test_training_data_is_curated_and_feature_encoding_matches():
    data = build_training_data(samples_per_career=2)
    assert len(data.features) == len(data.labels) == 42
    assert "synthetic" in data.description.lower()
    assert len(set(data.labels)) == 21
    assert all(feature.get("percentage", 0) > 0 for feature in data.features)

    vector = vector_from_profile(
        {
            "interests": ["Computers and Technology"],
            "strengths": ["Logical thinking"],
            "skills": [{"name": "Programming"}],
            "tenth_percentage": 82.5,
            "learning_preference": "practical",
        }
    )
    assert vector["interest=Computers and Technology"] == 1.0
    assert vector["strength=Logical thinking"] == 1.0
    assert vector["skill=Programming"] == 1.0
    assert vector["percentage"] == pytest.approx(0.825)
    assert vector["pref=practical"] == 1.0
