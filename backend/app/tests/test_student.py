"""Student profile and questionnaire API tests."""

from sqlalchemy import text

from app.extensions import db
from app.models import (
    ActivityLog,
    LearningRoadmap,
    Recommendation,
    SkillGapReport,
    StudentFeedback,
    StudentProfile,
    User,
)
from app.seeds.seed_careers import seed_careers

PASSWORD = "StrongPass1!"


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


def test_profile_and_options(client):
    create_student(client)
    response = client.get("/api/student/profile")
    assert response.status_code == 200
    assert response.get_json()["profile"]["full_name"] == "Aarav Sharma"

    options = client.get("/api/student/options")
    assert options.status_code == 200
    assert "Karnataka" in options.get_json()["states"]
    assert "Computers and Technology" in options.get_json()["interests"]


def test_profile_is_created_for_existing_user_without_profile(client, app):
    """Regression: get_or_create_profile() must persist a profile on a logged-in user."""

    user = User(
        full_name="No Profile Yet",
        email="without-profile@example.com",
        role="student",
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    assert StudentProfile.query.filter_by(user_id=user.id).first() is None

    assert client.post(
        "/api/auth/login",
        json={"email": "without-profile@example.com", "password": PASSWORD},
    ).status_code == 200

    first = client.get("/api/student/profile")
    assert first.status_code == 200
    profile_id = first.get_json()["profile"]["id"]
    assert StudentProfile.query.filter_by(user_id=user.id).count() == 1

    second = client.get("/api/student/profile")
    assert second.status_code == 200
    assert second.get_json()["profile"]["id"] == profile_id
    assert StudentProfile.query.filter_by(user_id=user.id).count() == 1


def test_questionnaire_saves_all_sections(client):
    create_student(client)
    response = client.post("/api/student/questionnaire", json=QUESTIONNAIRE)
    assert response.status_code == 200
    profile = response.get_json()["profile"]
    assert profile["tenth_percentage"] == 82.5
    assert set(profile["interests"]) == {"Computers and Technology", "Mathematics"}
    assert set(profile["strengths"]) == {"Logical thinking", "Problem-solving"}
    assert "Communication" in profile["skills"]
    assert profile["onboarding_completed"] is True

    summary = client.get("/api/student/summary")
    assert summary.status_code == 200
    assert summary.get_json()["onboarding_completed"] is True


def test_questionnaire_rejects_invalid_percentage(client):
    create_student(client)
    payload = dict(QUESTIONNAIRE, tenth_percentage=105)
    response = client.post("/api/student/questionnaire", json=payload)
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "validation_error"


def test_questionnaire_requires_only_class_10_percentage(client):
    create_student(client)
    response = client.post("/api/student/questionnaire", json={"tenth_percentage": 75.5})
    assert response.status_code == 200
    profile = response.get_json()["profile"]
    assert profile["onboarding_completed"] is True
    assert profile["tenth_percentage"] == 75.5
    assert profile["interests"] == []
    assert profile["strengths"] == []
    assert profile["education_board"] is None


def test_questionnaire_validates_optional_values_and_maybe_answer(client, app):
    create_student(client)
    invalid = client.post(
        "/api/student/questionnaire",
        json={"tenth_percentage": 80, "learning_preference": "telepathic"},
    )
    assert invalid.status_code == 400
    assert invalid.get_json()["error"]["code"] == "validation_error"

    accepted = client.post(
        "/api/student/questionnaire",
        json={"tenth_percentage": 80, "willing_to_relocate": "Maybe"},
    )
    assert accepted.status_code == 200
    with app.app_context():
        profile = StudentProfile.query.filter_by(
            user_id=User.query.filter_by(email="student@example.com").one().id
        ).one()
        assert profile.willing_to_relocate is None
        assert profile.learning_preference is None


def test_granular_updates(client):
    create_student(client)
    assert client.put("/api/student/interests", json={"interests": ["Science"]}).status_code == 200
    assert client.put("/api/student/strengths", json={"strengths": ["Creativity"]}).status_code == 200
    assert client.put("/api/student/skills", json={"skills": ["Programming"]}).status_code == 200
    response = client.patch("/api/student/preferences", json={"learning_preference": "theoretical"})
    assert response.status_code == 200
    assert response.get_json()["profile"]["learning_preference"] == "theoretical"


def test_admin_cannot_use_student_endpoints(client, app):
    with app.app_context():
        admin = User(
            full_name="Admin", email="admin@example.com", role="admin",
            is_email_verified=True, consent_data_collection=True,
        )
        admin.set_password(PASSWORD)
        db.session.add(admin)
        db.session.commit()

    assert client.post(
        "/api/auth/login", json={"email": "admin@example.com", "password": PASSWORD}
    ).status_code == 200
    assert client.get("/api/student/profile").status_code == 403


def test_account_deletion_requires_password(client, app):
    create_student(client)
    assert client.delete("/api/student/account", json={"confirm_password": "wrong"}).status_code == 403
    assert client.delete("/api/student/account", json={"confirm_password": PASSWORD}).status_code == 200
    with app.app_context():
        assert User.query.filter_by(email="student@example.com").first() is None


def test_account_deletion_removes_dependent_records(client, app):
    seed_careers()
    create_student(client)
    assert client.post("/api/student/questionnaire", json=QUESTIONNAIRE).status_code == 200

    generated = client.post("/api/recommendations/generate?limit=3")
    assert generated.status_code == 200
    records = generated.get_json()["recommendations"]
    assert records
    first = records[0]
    assert client.post(
        f"/api/recommendations/{first['id']}/feedback",
        json={"consent_given": True, "was_useful": True, "rating": 5},
    ).status_code == 200
    slug = first["career"]["slug"]
    assert client.post("/api/skill-gap/generate", json={"slug": slug}).status_code == 200
    assert client.post("/api/roadmaps/generate", json={"slug": slug}).status_code == 200

    with app.app_context():
        profile_id = User.query.filter_by(email="student@example.com").one().student_profile.id
        assert StudentFeedback.query.filter_by(student_profile_id=profile_id).count() == 1
        assert Recommendation.query.filter_by(student_profile_id=profile_id).count() >= 1
        assert SkillGapReport.query.filter_by(student_profile_id=profile_id).count() == 1
        assert LearningRoadmap.query.filter_by(student_profile_id=profile_id).count() == 1

    assert client.delete("/api/student/account", json={"confirm_password": PASSWORD}).status_code == 200

    with app.app_context():
        assert User.query.filter_by(email="student@example.com").first() is None
        assert StudentProfile.query.filter_by(id=profile_id).first() is None
        assert StudentFeedback.query.filter_by(student_profile_id=profile_id).count() == 0
        assert Recommendation.query.filter_by(student_profile_id=profile_id).count() == 0
        assert SkillGapReport.query.filter_by(student_profile_id=profile_id).count() == 0
        assert LearningRoadmap.query.filter_by(student_profile_id=profile_id).count() == 0
        assert all(log.user_id is None for log in ActivityLog.query.all())
        assert ActivityLog.query.filter_by(action="account_deleted").count() == 1
        assert db.session.execute(text("PRAGMA foreign_key_check")).fetchall() == []
