"""Phase 5 tests for minimal guidance fields and explainable recommendations.

These tests exercise the real API/service/model path without retraining the ML
model or claiming real-world accuracy. Staged probability patches only verify
that stored explanations match the scoring method actually used.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.extensions import db
from app.models import ActivityLog, Career, LearningResource, User
from app.seeds.seed_careers import seed_careers
from app.services.recommendation import engine
from app.services.recommendation.rules import score_career
from app.services.roadmap_service import generate_roadmap, update_task_status
from app.services.skill_gap_service import analyse_skill_gap

PASSWORD = "StrongPass1!"

RICH_QUESTIONNAIRE = {
    "age": 16,
    "state": "Karnataka",
    "district": "Bengaluru",
    "preferred_language": "English",
    "tenth_percentage": 82.5,
    "education_board": "CBSE",
    "school_type": "Private",
    "preferred_subjects": ["Mathematics", "Science"],
    "preferred_stream": "Science",
    "career_goals": ["Choose a higher education route", "Build job-ready skills"],
    "marksheet_upload_consent": True,
    "marksheet_note": "PCM subjects in Class 10",
    "interests": ["Computers and Technology", "Mathematics"],
    "strengths": ["Logical thinking", "Problem-solving"],
    "skills": ["Programming", "Logical thinking"],
    "learning_preference": "practical",
    "higher_education_interest": "Yes",
    "preferred_study_duration": "2-3 years",
    "budget_preference": "Moderate",
    "preferred_study_location": "Within my state",
    "willing_to_relocate": False,
}


def create_user(app, email: str, role: str = "student", full_name: str = "Phase Five Student"):
    user = User(
        full_name=full_name,
        email=email,
        role=role,
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email: str):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.get_json()


@pytest.fixture()
def seeded_app(app):
    seed_careers()
    return app


def make_profile(client, email: str, payload=None):
    create_user(client.application, email)
    login(client, email)
    body = dict(RICH_QUESTIONNAIRE)
    if payload is not None:
        body = payload
    response = client.post("/api/student/questionnaire", json=body)
    assert response.status_code == 200, response.get_json()
    return User.query.filter_by(email=email).one().student_profile


def career_by_slug(slug: str) -> Career:
    return Career.query.filter_by(slug=slug).one()


def created_id(response, key: str) -> int:
    assert response.status_code == 201, response.get_json()
    return response.get_json()[key]["id"]


def test_optional_guidance_fields_are_validated_and_never_block_finalisation(client):
    create_user(client.application, "phase5-assessment@example.com")
    login(client, "phase5-assessment@example.com")

    options = client.get("/api/student/options")
    assert options.status_code == 200
    payload = options.get_json()
    assert "Mathematics" in payload["subjects"]
    assert "Science" in payload["streams"]
    assert "Build job-ready skills" in payload["career_goals"]

    minimal = client.post("/api/student/questionnaire", json={"tenth_percentage": 76.5})
    assert minimal.status_code == 200
    profile = minimal.get_json()["profile"]
    assert profile["onboarding_completed"] is True
    assert profile["tenth_percentage"] == 76.5
    assert profile["preferred_subjects"] == []
    assert profile["preferred_stream"] is None
    assert profile["career_goals"] == []
    assert profile["marksheet_upload_consent"] is False
    assert profile["marksheet_note"] is None
    missing = set(profile["missing_guidance_fields"])
    assert {"preferred_subjects", "preferred_stream", "career_goals", "interests"} <= missing

    invalid_payloads = [
        {"preferred_subjects": "Mathematics"},
        {"preferred_subjects": ["Unlisted subject"]},
        {"preferred_stream": "Unlisted stream"},
        {"career_goals": ["Unlisted goal"]},
        {"marksheet_upload_consent": "yes"},
        {"marksheet_note": "x" * 501},
    ]
    for invalid in invalid_payloads:
        body = dict(RICH_QUESTIONNAIRE)
        body.update(invalid)
        response = client.post("/api/student/questionnaire", json=body)
        assert response.status_code == 400, invalid
        assert response.get_json()["error"]["code"] == "validation_error"

    rich = client.post("/api/student/questionnaire", json=RICH_QUESTIONNAIRE)
    assert rich.status_code == 200
    saved = rich.get_json()["profile"]
    assert saved["preferred_subjects"] == ["Mathematics", "Science"]
    assert saved["preferred_stream"] == "Science"
    assert saved["career_goals"] == [
        "Choose a higher education route",
        "Build job-ready skills",
    ]
    assert saved["marksheet_upload_consent"] is True
    assert saved["marksheet_note"] == "PCM subjects in Class 10"
    assert "preferred_subjects" not in saved["missing_guidance_fields"]
    assert "preferred_stream" not in saved["missing_guidance_fields"]
    assert "career_goals" not in saved["missing_guidance_fields"]

    summary = client.get("/api/student/summary")
    assert summary.status_code == 200
    assert "preferred_subjects" not in summary.get_json()["missing_guidance_fields"]


def test_rule_context_is_capped_traceable_and_optional(seeded_app):
    career = career_by_slug("software-developer")
    contextual_profile = {
        "tenth_percentage": 82.5,
        "preferred_subjects": ["Mathematics", "Computer Science"],
        "preferred_stream": "Science",
        "career_goals": ["Choose a higher education route"],
    }
    contextual = score_career(contextual_profile, career)
    points = contextual["components"]["academic_context"]
    assert 0 < points <= 5
    assert any("Optional context aligns here" in reason for reason in contextual["reasons"])

    without_context = score_career({"tenth_percentage": 82.5}, career)
    assert without_context["components"]["academic_context"] == 0
    assert any("were not supplied" in reason for reason in without_context["reasons"])


def test_recommendations_store_breakdown_and_limited_data_fallback(
    seeded_app, client, monkeypatch
):
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: None)
    limited = make_profile(client, "phase5-limited@example.com", {"tenth_percentage": 80})
    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        records, ml_available = engine.generate_recommendations(limited, limit=4)

    assert ml_available is False
    assert records
    for record in records:
        breakdown = record.score_breakdown
        assert breakdown["scoring_mode"] == "rules_only"
        assert breakdown["rule_total"] == record.rule_score
        assert breakdown["rule_contribution"] == record.compatibility_score
        assert breakdown["ml_contribution"] == 0
        assert set(breakdown["rule_components"]) == {
            "interests",
            "strengths",
            "skills",
            "academic_alignment",
            "learning_preference",
            "state_applicability",
            "academic_context",
        }
        assert record.explanation_inputs["data_sufficiency"] == "limited"
        assert "Class 10 percentage" in record.explanation_inputs["used"]
        assert any("Only limited profile information" in reason for reason in record.match_reasons)
        assert not any("trained model" in reason.lower() for reason in record.match_reasons)

    client.post("/api/auth/logout")
    probabilities = {career.slug: 0.5 for career in Career.query.all()}
    monkeypatch.setattr(engine, "predict_probabilities", lambda vectors: probabilities)
    rich = make_profile(client, "phase5-rich@example.com")
    with seeded_app.test_request_context("/api/recommendations/generate", method="POST"):
        hybrid, ml_available = engine.generate_recommendations(rich, limit=4)

    assert ml_available is True
    for record in hybrid:
        breakdown = record.score_breakdown
        assert breakdown["scoring_mode"] == "hybrid"
        assert breakdown["weights_applied"] == {"rules": 0.65, "ml": 0.35}
        assert breakdown["ml_contribution"] == 17.5
        assert breakdown["rule_total"] == record.rule_score
        assert record.explanation_inputs["data_sufficiency"] == "rich"
        assert not any("Only limited profile information" in reason for reason in record.match_reasons)


def test_skill_gap_explains_suggested_levels_and_next_steps(seeded_app, client):
    profile = make_profile(
        client,
        "phase5-skillgap@example.com",
        dict(RICH_QUESTIONNAIRE, skills=["Programming", "Communication"]),
    )
    career = career_by_slug("software-developer")

    with seeded_app.test_request_context("/api/skill-gap/generate", method="POST"):
        report, analysis = analyse_skill_gap(profile, career, persist=False)

    assert report is None
    expected = {"core": "advanced", "important": "intermediate", "helpful": "beginner"}
    items = analysis["matching_skills"] + analysis["missing_skills"]
    assert items
    for item in items:
        assert item["suggested_proficiency"] == expected[item["importance"]]
        assert item["why_needed"]
        assert "next_step" in item
    for item in analysis["missing_skills"]:
        assert item["next_step"]
        assert item["suggestion"] == item["next_step"]
    assert "core=3/advanced" in analysis["method"]
    assert all("source_label" in resource for resource in analysis["recommended_resources"])

    with seeded_app.test_request_context("/api/skill-gap/generate", method="POST"):
        saved, _ = analyse_skill_gap(profile, career, persist=True)
    stored = saved.to_dict()
    assert all("why_needed" in item for item in stored["matching_skills"] + stored["missing_skills"])


def test_roadmap_task_kinds_are_explained_and_progress_is_preserved(seeded_app, client):
    profile = make_profile(client, "phase5-roadmap@example.com")
    career = career_by_slug("software-developer")

    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        roadmap, created = generate_roadmap(profile, career)

    assert created is True
    kinds = {task.task_kind for task in roadmap.tasks}
    assert {"milestone", "practice", "project", "review"} <= kinds
    assert all(task.task_kind in {"milestone", "practice", "project", "resource", "review"} for task in roadmap.tasks)
    assert any("Suggested level:" in (task.description or "") for task in roadmap.tasks)
    assert any(task.task_kind == "milestone" and task.stage == 1 for task in roadmap.tasks)
    assert all("task_kind" in task.to_dict() for task in roadmap.tasks)

    first_practice = next(task for task in roadmap.tasks if task.task_kind == "practice")
    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        updated = update_task_status(roadmap, first_practice.id, "completed")
    assert updated.status == "completed"

    with seeded_app.test_request_context("/api/roadmaps/generate", method="POST"):
        again, created = generate_roadmap(profile, career)
    assert created is False
    assert again.id == roadmap.id
    assert [task.task_kind for task in again.tasks] == [task.task_kind for task in roadmap.tasks]
    assert next(task for task in again.tasks if task.id == first_practice.id).status == "completed"


def test_catalogue_source_metadata_is_validated_persisted_and_audited(client, app):
    admin = create_user(app, "phase5-admin@example.com", role="admin", full_name="Phase Five Admin")
    login(client, "phase5-admin@example.com")
    today = date.today()
    checked = today - timedelta(days=10)

    future = client.post(
        "/api/admin/careers",
        json={
            "name": "Future Date Career",
            "slug": "future-date-career",
            "category": "Engineering",
            "last_verified_date": (today + timedelta(days=1)).isoformat(),
        },
    )
    assert future.status_code == 400
    assert "future" in future.get_json()["error"]["message"].lower()

    bad_source_url = client.post(
        "/api/admin/careers",
        json={
            "name": "Bad Source Career",
            "slug": "bad-source-career",
            "category": "Engineering",
            "source_url": "ftp://example.edu/rules",
        },
    )
    assert bad_source_url.status_code == 400
    assert "http" in bad_source_url.get_json()["error"]["message"].lower()

    pathway_id = created_id(
        client.post(
            "/api/admin/pathways",
            json={
                "name": "Phase Five Science Route",
                "category": "PUC / Higher Secondary",
                "source_reference": "https://example.edu/science-route",
                "source_name": "State board portal",
                "source_url": "https://example.edu/science-route",
                "last_verified_date": checked.isoformat(),
                "applicable_conditions": "Science subjects in Class 10",
            },
        ),
        "pathway",
    )
    pathway_payload = client.get("/api/admin/catalogue/options").get_json()
    pathway = next(item for item in pathway_payload["pathways"] if item["id"] == pathway_id)
    assert pathway["source_label"] == "Indicative · State board portal"
    assert pathway["freshness_label"] == "Recently checked"
    assert pathway["applicable_conditions"] == "Science subjects in Class 10"

    created = client.post(
        "/api/admin/careers",
        json={
            "name": "Phase Five Verified Career",
            "slug": "phase5-verified-career",
            "category": "Engineering",
            "education_pathway_id": pathway_id,
            "verification_status": "verified",
            "source_reference": "https://example.edu/verified-career",
            "source_name": "Official career page",
            "source_url": "https://example.edu/verified-career",
            "last_verified_date": checked.isoformat(),
            "applicable_conditions": "Check state-specific cut-offs",
        },
    )
    career_id = created_id(created, "career")
    career_payload = created.get_json()["career"]
    assert career_payload["source_label"] == "Admin verified · Official career page"
    assert career_payload["freshness_label"] == "Recently checked"
    assert career_payload["freshness_note"].startswith("Recently checked")
    assert career_payload["applicable_conditions"] == "Check state-specific cut-offs"

    career = db.session.get(Career, career_id)
    assert career.source_name == "Official career page"
    assert career.source_url == "https://example.edu/verified-career"
    assert career.last_verified_date == checked
    assert career.applicable_conditions == "Check state-specific cut-offs"

    skill_id = created_id(
        client.post("/api/admin/skills", json={"name": "Phase Five Source Skill"}), "skill"
    )
    resource = client.post(
        "/api/admin/learning-resources",
        json={
            "title": "Phase Five Sourced Resource",
            "url": "https://example.edu/resource",
            "skill_id": skill_id,
            "career_id": career_id,
            "source_reference": "https://example.edu/resource",
            "source_name": "Official provider",
            "last_verified_date": checked.isoformat(),
        },
    )
    assert resource.status_code == 201
    resource_payload = resource.get_json()["resource"]
    assert resource_payload["source_label"] == "Indicative · Official provider"
    assert db.session.get(LearningResource, resource_payload["id"]).source_name == "Official provider"

    audit = ActivityLog.query.filter_by(
        user_id=admin.id, action="catalogue_career_created"
    ).all()
    assert audit and audit[-1].details["career_id"] == career_id

    rejected_update = client.patch(
        f"/api/admin/careers/{career_id}/eligibility",
        json={"last_verified_date": (today + timedelta(days=1)).isoformat()},
    )
    assert rejected_update.status_code == 400
    db.session.expire(career)
    assert career.last_verified_date == checked

    client.post("/api/auth/logout")
    create_user(app, "phase5-student@example.com", role="student")
    login(client, "phase5-student@example.com")
    denied_create = client.post(
        "/api/admin/careers",
        json={"name": "Denied Career", "slug": "denied-career", "category": "Engineering"},
    )
    assert denied_create.status_code == 403
    denied_patch = client.patch(
        f"/api/admin/careers/{career_id}", json={"source_name": "Student overwrite"}
    )
    assert denied_patch.status_code == 403
    db.session.expire(career)
    assert career.source_name == "Official career page"
