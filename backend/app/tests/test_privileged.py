"""Admin and counsellor RBAC/API tests."""

from __future__ import annotations

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import (
    Career,
    GuidanceNote,
    Institution,
    InstitutionMembership,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.seeds.seed_careers import seed_careers

PASSWORD = "StrongPass1!"


@pytest.fixture()
def seeded_client(client):
    seed_careers()
    return client


def create_privileged(app, role: str, email: str):
    user = User(
        full_name=f"Test {role.title()}",
        email=email,
        role=role,
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    if role == "counsellor":
        from app.models import CounsellorProfile

        user.counsellor_profile = CounsellorProfile(is_active=True)
    db.session.add(user)
    db.session.commit()
    return user.id


def setup_institution(app, admin_email: str, counsellor_emails=(), student_emails=()):
    """Create one demo institution with active memberships for RBAC tests."""
    institution = Institution.query.filter_by(code="demo-school").first()
    if institution is None:
        institution = Institution(
            name="Demo School", code="demo-school", institution_type="school", is_active=True
        )
        db.session.add(institution)
        db.session.flush()

    memberships = [
        (admin_email, "institution_admin"),
        *[(email, "counsellor") for email in counsellor_emails],
        *[(email, "student") for email in student_emails],
    ]
    for email, role in memberships:
        user = User.query.filter_by(email=email).first()
        if user is None:
            continue
        existing = InstitutionMembership.query.filter_by(
            user_id=user.id, institution_id=institution.id, membership_role=role
        ).first()
        if existing is None:
            db.session.add(
                InstitutionMembership(
                    user_id=user.id,
                    institution_id=institution.id,
                    membership_role=role,
                    status="active",
                )
            )
        if role == "student":
            existing_consent = StudentSchoolConsent.query.filter_by(
                user_id=user.id,
                institution_id=institution.id,
                withdrawn_at=None,
            ).first()
            if existing_consent is None:
                db.session.add(
                    StudentSchoolConsent(
                        user_id=user.id,
                        institution_id=institution.id,
                        school_participation=True,
                        data_sharing=True,
                        counsellor_access=True,
                        guardian_required=False,
                        guardian_consent=False,
                        granted_at=utcnow(),
                    )
                )
    db.session.commit()
    return institution


def login(client, email: str):
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200


def create_student(client, app, email="student@example.com"):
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
    otp = registered.get_json()["dev_otp"]
    client.post("/api/auth/verify-email", json={"email": email, "otp": otp})
    login(client, email)
    client.post(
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
            "skills": [{"name": "Communication", "proficiency": "intermediate"}],
            "learning_preference": "practical",
            "higher_education_interest": "Yes",
            "preferred_study_duration": "2-3 years",
            "budget_preference": "Moderate",
            "preferred_study_location": "Within my state",
            "willing_to_relocate": False,
        },
    )
    return StudentProfile.query.filter_by(
        user_id=User.query.filter_by(email=email).first().id
    ).first().id


def test_student_cannot_use_privileged_endpoints(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    create_student(seeded_client, app)
    assert seeded_client.get("/api/admin/overview").status_code == 403
    assert seeded_client.get("/api/counsellor/overview").status_code == 403


def test_admin_overview_counsellor_creation_and_catalogue_update(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    setup_institution(app, "admin@example.com")
    login(seeded_client, "admin@example.com")

    overview = seeded_client.get("/api/admin/overview")
    assert overview.status_code == 200
    assert overview.get_json()["overview"]["careers"] == 21
    assert "available" in overview.get_json()["model"]

    weak = seeded_client.post(
        "/api/admin/counsellors",
        json={
            "full_name": "Ravi Counsellor",
            "email": "ravi@example.com",
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak.status_code == 400
    assert weak.get_json()["error"]["code"] == "weak_password"

    created = seeded_client.post(
        "/api/admin/counsellors",
        json={
            "full_name": "Ravi Counsellor",
            "email": "ravi@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "specialization": "Class 10 pathways",
        },
    )
    assert created.status_code == 201
    with app.app_context():
        user = User.query.filter_by(email="ravi@example.com").first()
        assert user.role == "counsellor"
        assert user.counsellor_profile.specialization == "Class 10 pathways"

    duplicate = seeded_client.post(
        "/api/admin/counsellors",
        json={
            "full_name": "Other Counsellor",
            "email": "ravi@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        },
    )
    assert duplicate.status_code == 409

    counsellors = seeded_client.get("/api/admin/counsellors")
    assert counsellors.status_code == 200
    assert len(counsellors.get_json()["counsellors"]) == 1

    career = Career.query.first()
    updated = seeded_client.patch(
        f"/api/admin/careers/{career.id}",
        json={"description": "Admin verified description.", "verification_status": "verified"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["career"]["verification_status"] == "verified"
    detail = seeded_client.get(f"/api/careers/{career.slug}").get_json()["career"]
    assert detail["description"] == "Admin verified description."
    assert detail["verification_label"] == "Verified"
    assert detail["verification_note"].startswith("Admin-reviewed catalogue record")

    rejected = seeded_client.patch(
        f"/api/admin/careers/{career.id}",
        json={"source_reference": "", "verification_status": "verified"},
    )
    assert rejected.status_code == 400
    assert rejected.get_json()["error"]["code"] == "validation_error"
    assert seeded_client.get(f"/api/careers/{career.slug}").get_json()["career"]["source_reference"]

    activity = seeded_client.get("/api/admin/activity")
    assert activity.status_code == 200
    assert any(item["action"] == "career_updated" for item in activity.get_json()["activity"])


def test_admin_assigns_and_counsellor_guides_student(seeded_client, app):
    admin_id = create_privileged(app, "admin", "admin@example.com")
    create_privileged(app, "counsellor", "ravi@example.com")
    student_profile_id = create_student(seeded_client, app)
    setup_institution(
        app,
        "admin@example.com",
        counsellor_emails=["ravi@example.com"],
        student_emails=["student@example.com"],
    )
    roadmap_id = seeded_client.post(
        "/api/roadmaps/generate", json={"slug": "software-developer"}
    ).get_json()["roadmap"]["id"]
    assert seeded_client.post("/api/auth/logout").status_code == 200

    login(seeded_client, "admin@example.com")
    students = seeded_client.get("/api/admin/students")
    assert students.status_code == 200
    assert students.get_json()["total"] == 1

    detail = seeded_client.get(f"/api/admin/students/{student_profile_id}")
    assert detail.status_code == 200
    assert detail.get_json()["student"]["user"]["email"] == "student@example.com"

    counsellor_profile_id = User.query.filter_by(email="ravi@example.com").first().counsellor_profile.id
    assigned = seeded_client.post(
        "/api/admin/assignments",
        json={"student_profile_id": student_profile_id, "counsellor_profile_id": counsellor_profile_id},
    )
    assert assigned.status_code == 201
    assignment_id = db.session.get(StudentCounsellorAssignment, assigned.get_json()["assignment"]["id"]).id

    deactivated = seeded_client.patch("/api/admin/users/1/status", json={"is_active": False})
    # User id 1 is the admin account created above; self-deactivation is blocked.
    assert deactivated.status_code == 400
    assert admin_id == 1

    assert seeded_client.post("/api/auth/logout").status_code == 200
    login(seeded_client, "ravi@example.com")

    counsellor_students = seeded_client.get("/api/counsellor/students")
    assert counsellor_students.status_code == 200
    assert len(counsellor_students.get_json()["students"]) == 1

    counsellor_detail = seeded_client.get(f"/api/counsellor/students/{student_profile_id}")
    assert counsellor_detail.status_code == 200
    assert counsellor_detail.get_json()["roadmaps"][0]["id"] == roadmap_id

    note = seeded_client.post(
        f"/api/counsellor/students/{student_profile_id}/notes",
        json={"note": "Start with a short programming course.", "roadmap_id": roadmap_id},
    )
    assert note.status_code == 201
    note_id = note.get_json()["note"]["id"]

    reviewed = seeded_client.patch(
        f"/api/counsellor/roadmaps/{roadmap_id}",
        json={"review_note": "Reviewed in a guidance session.", "status": "active"},
    )
    assert reviewed.status_code == 200
    assert reviewed.get_json()["roadmap"]["review_note"] == "Reviewed in a guidance session."

    task_id = reviewed.get_json()["roadmap"]["tasks"][0]["id"]
    task_note = seeded_client.patch(
        f"/api/counsellor/roadmaps/{roadmap_id}/tasks/{task_id}",
        json={"counsellor_notes": "Confirm the diploma eligibility rules."},
    )
    assert task_note.status_code == 200
    assert task_note.get_json()["task"]["counsellor_notes"] == "Confirm the diploma eligibility rules."

    assert seeded_client.patch(f"/api/counsellor/notes/{note_id}", json={"note": "Updated note."}).status_code == 200
    assert seeded_client.delete(f"/api/counsellor/notes/{note_id}").status_code == 200
    with app.app_context():
        assert GuidanceNote.query.count() == 0

    # Unassigned student must be inaccessible.
    other_id = create_student(seeded_client, app, "second@example.com")
    # create_student logs in as the second student; switch back to the counsellor.
    assert seeded_client.post("/api/auth/logout").status_code == 200
    login(seeded_client, "ravi@example.com")
    assert seeded_client.get(f"/api/counsellor/students/{other_id}").status_code == 404

    assert seeded_client.post("/api/auth/logout").status_code == 200
    login(seeded_client, "admin@example.com")
    assert seeded_client.delete(f"/api/admin/assignments/{assignment_id}").status_code == 200


def test_admin_status_change_invalidates_existing_sessions(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    create_student(seeded_client, app)
    setup_institution(app, "admin@example.com", student_emails=["student@example.com"])
    student = User.query.filter_by(email="student@example.com").one()

    # A second browser keeps its own signed session cookie.
    student_session = FlaskClient(app)
    assert student_session.post(
        "/api/auth/login", json={"email": student.email, "password": PASSWORD}
    ).status_code == 200
    assert student_session.get("/api/auth/me").status_code == 200

    assert seeded_client.post("/api/auth/logout").status_code == 200
    login(seeded_client, "admin@example.com")
    deactivated = seeded_client.patch(
        f"/api/admin/users/{student.id}/status", json={"is_active": False}
    )
    assert deactivated.status_code == 200

    stale = student_session.get("/api/auth/me")
    assert stale.status_code == 401
    assert stale.get_json()["error"]["code"] == "session_invalidated"

    db.session.refresh(student)
    assert student.session_version == 1
    assert student.is_active is False


def test_revoked_assignment_blocks_existing_note_edits(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    create_privileged(app, "counsellor", "ravi@example.com")
    profile_id = create_student(seeded_client, app)
    setup_institution(
        app,
        "admin@example.com",
        counsellor_emails=["ravi@example.com"],
        student_emails=["student@example.com"],
    )
    counsellor_id = User.query.filter_by(email="ravi@example.com").one().counsellor_profile.id

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "admin@example.com")
    assigned = seeded_client.post(
        "/api/admin/assignments",
        json={"student_profile_id": profile_id, "counsellor_profile_id": counsellor_id},
    )
    assert assigned.status_code == 201
    assignment_id = assigned.get_json()["assignment"]["id"]

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "ravi@example.com")
    note = seeded_client.post(
        f"/api/counsellor/students/{profile_id}/notes", json={"note": "Initial guidance"}
    )
    assert note.status_code == 201
    note_id = note.get_json()["note"]["id"]

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "admin@example.com")
    assert seeded_client.delete(f"/api/admin/assignments/{assignment_id}").status_code == 200

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "ravi@example.com")
    blocked_update = seeded_client.patch(
        f"/api/counsellor/notes/{note_id}", json={"note": "Should be blocked"}
    )
    blocked_delete = seeded_client.delete(f"/api/counsellor/notes/{note_id}")
    assert blocked_update.status_code == 404
    assert blocked_delete.status_code == 404
    assert db.session.get(GuidanceNote, note_id) is not None
