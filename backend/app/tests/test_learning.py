"""Skill-gap analysis and learning-roadmap API tests."""

from __future__ import annotations

import pytest

from app.models import LearningRoadmap, RoadmapTask, SkillGapReport
from app.seeds.seed_careers import seed_careers

PASSWORD = "StrongPass1!"


@pytest.fixture()
def seeded_client(client):
    seed_careers()
    return client


def create_student(client):
    registered = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Sharma",
            "email": "student@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    assert registered.status_code == 201
    otp = registered.get_json()["dev_otp"]
    assert client.post("/api/auth/verify-email", json={"email": "student@example.com", "otp": otp}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "student@example.com", "password": PASSWORD}).status_code == 200
    assert client.post(
        "/api/student/questionnaire",
        json={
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
        },
    ).status_code == 200


def test_skill_gap_analysis(seeded_client, app):
    create_student(seeded_client)
    response = seeded_client.post("/api/skill-gap/generate", json={"slug": "software-developer"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["analysis"]["score_type"] == "weighted_skill_coverage"
    assert 0 <= payload["analysis"]["coverage_score"] <= 100
    assert "eligibility decision" in payload["analysis"]["caveat"]

    missing_names = {item["name"] for item in payload["analysis"]["missing_skills"]}
    matching_names = {item["name"] for item in payload["analysis"]["matching_skills"]}
    assert "Programming" in missing_names
    assert "Logical thinking" in matching_names
    assert payload["report"]["career"]["slug"] == "software-developer"
    assert payload["analysis"]["recommended_resources"]

    listed = seeded_client.get("/api/skill-gap").get_json()
    assert len(listed["reports"]) == 1
    detail = seeded_client.get(f"/api/skill-gap/{payload['report']['id']}")
    assert detail.status_code == 200

    with app.app_context():
        assert SkillGapReport.query.count() == 1


def test_skill_gap_requires_active_career(seeded_client):
    create_student(seeded_client)
    assert seeded_client.post("/api/skill-gap/generate", json={}).status_code == 400
    assert seeded_client.post("/api/skill-gap/generate", json={"slug": "missing"}).status_code == 400


def test_roadmap_generation_progress_and_idempotency(seeded_client, app):
    create_student(seeded_client)
    response = seeded_client.post("/api/roadmaps/generate", json={"slug": "software-developer"})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["created"] is True
    roadmap = payload["roadmap"]
    assert roadmap["progress_percent"] == 0
    assert len(roadmap["tasks"]) >= 5
    assert roadmap["tasks"][0]["title"] == "Verify eligibility and course options"
    # A reported core/important skill must produce a reinforcement task too.
    assert any(
        task["title"] == "Apply Logical thinking in practice" for task in roadmap["tasks"]
    )
    stages = {task["stage"] for task in roadmap["tasks"]}
    assert stages == {1, 2, 3, 4, 5}
    assert all(task["status"] == "pending" for task in roadmap["tasks"])

    first_task = roadmap["tasks"][0]
    updated = seeded_client.patch(
        f"/api/roadmaps/{roadmap['id']}/tasks/{first_task['id']}",
        json={"status": "completed"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["progress_percent"] > 0
    assert updated.get_json()["task"]["completed_at"] is not None

    invalid = seeded_client.patch(
        f"/api/roadmaps/{roadmap['id']}/tasks/{first_task['id']}",
        json={"status": "unknown"},
    )
    assert invalid.status_code == 400

    repeated = seeded_client.post("/api/roadmaps/generate", json={"slug": "software-developer"})
    assert repeated.status_code == 200
    assert repeated.get_json()["created"] is False
    assert repeated.get_json()["roadmap"]["id"] == roadmap["id"]
    assert len(repeated.get_json()["roadmap"]["tasks"]) == len(roadmap["tasks"])

    listed = seeded_client.get("/api/roadmaps").get_json()
    assert len(listed["roadmaps"]) == 1
    detail = seeded_client.get(f"/api/roadmaps/{roadmap['id']}")
    assert detail.status_code == 200

    assert seeded_client.patch(
        f"/api/roadmaps/{roadmap['id']}", json={"status": "paused"}
    ).get_json()["roadmap"]["status"] == "paused"

    with app.app_context():
        assert LearningRoadmap.query.count() == 1
        assert RoadmapTask.query.count() == len(roadmap["tasks"])


def test_student_cannot_access_another_students_roadmap(seeded_client):
    create_student(seeded_client)
    roadmap_id = seeded_client.post(
        "/api/roadmaps/generate", json={"slug": "software-developer"}
    ).get_json()["roadmap"]["id"]
    assert seeded_client.post("/api/auth/logout").status_code == 200

    registered = seeded_client.post(
        "/api/auth/register",
        json={
            "full_name": "Second Student",
            "email": "second@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    otp = registered.get_json()["dev_otp"]
    seeded_client.post("/api/auth/verify-email", json={"email": "second@example.com", "otp": otp})
    seeded_client.post("/api/auth/login", json={"email": "second@example.com", "password": PASSWORD})
    assert seeded_client.get(f"/api/roadmaps/{roadmap_id}").status_code == 404
