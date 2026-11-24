"""Phase 3 tenancy, RBAC/ABAC and student portability regression tests."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Career,
    CounsellorProfile,
    Institution,
    InstitutionMembership,
    Recommendation,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow

PASSWORD = "StrongPass1!"


def make_user(email: str, role: str) -> User:
    user = User(
        full_name=f"Test {role.title()}",
        email=email,
        role=role,
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    if role == "student":
        user.student_profile = StudentProfile(user=user)
    if role == "counsellor":
        user.counsellor_profile = CounsellorProfile(is_active=True)
    db.session.add(user)
    db.session.flush()
    return user


def make_institution(name: str, code: str) -> Institution:
    institution = Institution(name=name, code=code, is_active=True)
    db.session.add(institution)
    db.session.flush()
    return institution


def add_membership(user_id: int, institution_id: int, role: str) -> InstitutionMembership:
    membership = InstitutionMembership(
        user_id=user_id,
        institution_id=institution_id,
        membership_role=role,
        status="active",
    )
    db.session.add(membership)
    db.session.flush()
    return membership


def add_consent(
    user_id: int, institution_id: int, *, counsellor_access: bool = True
) -> StudentSchoolConsent:
    record = StudentSchoolConsent(
        user_id=user_id,
        institution_id=institution_id,
        school_participation=True,
        data_sharing=True,
        counsellor_access=counsellor_access,
        guardian_required=False,
        guardian_consent=False,
        granted_at=utcnow(),
    )
    db.session.add(record)
    db.session.flush()
    return record


def login(client, email: str):
    response = client.post(
        "/api/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.get_data(as_text=True)


def make_recommendation(profile: StudentProfile) -> Recommendation:
    career = Career(
        name="Software Developer",
        slug="software-developer",
        category="Technology",
        is_active=True,
    )
    db.session.add(career)
    db.session.flush()
    record = Recommendation(
        student_profile_id=profile.id,
        career_id=career.id,
        compatibility_score=88.0,
        rule_score=88.0,
        model_version="rules-only-v1",
    )
    db.session.add(record)
    db.session.flush()
    return record


def test_individual_student_keeps_existing_workflow(client):
    student = make_user("individual@example.com", "student")
    db.session.commit()

    login(client, student.email)
    tenants = client.get("/api/tenants")
    assert tenants.status_code == 200
    assert tenants.get_json()["institutions"] == []
    assert tenants.get_json()["active_institution_id"] is None
    assert client.get("/api/student/profile").status_code == 200
    assert client.get("/api/admin/students").status_code == 403


def test_staff_with_multiple_institutions_must_select_active_tenant(client):
    admin = make_user("multi@example.com", "admin")
    first = make_institution("First School", "first-school")
    second = make_institution("Second School", "second-school")
    add_membership(admin.id, first.id, "institution_admin")
    add_membership(admin.id, second.id, "institution_admin")
    db.session.commit()

    login(client, admin.email)
    initial = client.get("/api/tenants/active")
    assert initial.status_code == 200
    assert initial.get_json()["active_institution"] is None
    assert client.get("/api/admin/counsellors").status_code == 403

    forged_header = client.get(
        "/api/tenants",
        headers={"X-Tenant-Id": str(second.id), "X-Institution-Id": str(second.id)},
    )
    assert forged_header.get_json()["active_institution_id"] is None

    forged_body = client.post(
        "/api/tenants/active", json={"institution_id": 99999}
    )
    assert forged_body.status_code == 403
    assert client.get("/api/tenants").get_json()["active_institution_id"] is None

    selected = client.post(
        "/api/tenants/active", json={"institution_id": first.id}
    )
    assert selected.status_code == 200
    assert client.get("/api/admin/counsellors").status_code == 200

    # Headers must not be able to move the validated active tenant.
    client.get(
        "/api/tenants",
        headers={"X-Tenant-Id": str(second.id), "X-Institution-Id": str(second.id)},
    )
    assert client.get("/api/tenants").get_json()["active_institution_id"] == first.id


def test_student_can_have_only_one_active_school_membership(app):
    student = make_user("one-school@example.com", "student")
    first = make_institution("First School", "first-school")
    second = make_institution("Second School", "second-school")
    add_membership(student.id, first.id, "student")
    db.session.commit()

    with pytest.raises(IntegrityError):
        with db.session.begin_nested():
            db.session.add(
                InstitutionMembership(
                    user_id=student.id,
                    institution_id=second.id,
                    membership_role="student",
                    status="active",
                )
            )
    db.session.rollback()


def test_global_admin_without_membership_cannot_read_student_data(client):
    admin = make_user("global@example.com", "admin")
    student = make_user("student@example.com", "student")
    db.session.commit()

    login(client, admin.email)
    assert client.get("/api/admin/overview").status_code == 200
    students = client.get("/api/admin/students")
    assert students.status_code == 403
    detail = client.get(f"/api/admin/students/{student.student_profile.id}")
    assert detail.status_code == 403


def test_cross_school_admin_and_counsellor_are_denied(client):
    admin = make_user("admin-a@example.com", "admin")
    counsellor = make_user("counsellor-a@example.com", "counsellor")
    student_b = make_user("student-b@example.com", "student")
    school_a = make_institution("School A", "school-a")
    school_b = make_institution("School B", "school-b")
    add_membership(admin.id, school_a.id, "institution_admin")
    add_membership(counsellor.id, school_a.id, "counsellor")
    add_membership(student_b.id, school_b.id, "student")
    # A deliberately forged assignment must still fail the institution match.
    db.session.add(
        StudentCounsellorAssignment(
            student_profile_id=student_b.student_profile.id,
            counsellor_profile_id=counsellor.counsellor_profile.id,
            assigned_by_user_id=admin.id,
            institution_id=school_a.id,
            is_active=True,
        )
    )
    db.session.commit()

    login(client, admin.email)
    students = client.get("/api/admin/students")
    assert students.status_code == 200
    assert students.get_json()["total"] == 0
    assert client.get(f"/api/admin/students/{student_b.student_profile.id}").status_code == 403
    client.post("/api/auth/logout")

    login(client, counsellor.email)
    assert client.get("/api/counsellor/students").get_json()["students"] == []
    assert client.get(f"/api/counsellor/students/{student_b.student_profile.id}").status_code == 404


def test_transfer_preserves_owned_data_and_revokes_former_school(client):
    admin = make_user("transfer-admin@example.com", "admin")
    counsellor = make_user("transfer-counsellor@example.com", "counsellor")
    student = make_user("transfer-student@example.com", "student")
    old_school = make_institution("Old School", "old-school")
    new_school = make_institution("New School", "new-school")
    add_membership(admin.id, old_school.id, "institution_admin")
    add_membership(admin.id, new_school.id, "institution_admin")
    add_membership(counsellor.id, old_school.id, "counsellor")
    old_membership = add_membership(student.id, old_school.id, "student")
    add_consent(student.id, old_school.id)
    add_consent(student.id, new_school.id)
    assignment = StudentCounsellorAssignment(
        student_profile_id=student.student_profile.id,
        counsellor_profile_id=counsellor.counsellor_profile.id,
        assigned_by_user_id=admin.id,
        institution_id=old_school.id,
        is_active=True,
    )
    db.session.add(assignment)
    recommendation = make_recommendation(student.student_profile)
    db.session.commit()

    login(client, admin.email)
    client.post("/api/tenants/active", json={"institution_id": old_school.id})
    before_version = student.session_version
    response = client.post(
        f"/api/tenants/students/{student.id}/transfer",
        json={"institution_id": new_school.id},
    )
    assert response.status_code == 200, response.get_data(as_text=True)

    db.session.refresh(old_membership)
    db.session.refresh(assignment)
    db.session.refresh(student)
    assert old_membership.status == "inactive"
    assert old_membership.deactivated_at is not None
    assert assignment.is_active is False
    assert student.session_version == before_version + 1
    assert Recommendation.query.filter_by(id=recommendation.id).count() == 1

    assert client.get(f"/api/admin/students/{student.student_profile.id}").status_code == 403
    client.post("/api/tenants/active", json={"institution_id": new_school.id})
    assert client.get(f"/api/admin/students/{student.student_profile.id}").status_code == 200


def test_school_exit_retains_account_and_invalidates_session(client):
    student = make_user("leaver@example.com", "student")
    school = make_institution("Leaver School", "leaver-school")
    membership = add_membership(student.id, school.id, "student")
    recommendation = make_recommendation(student.student_profile)
    db.session.commit()

    login(client, student.email)
    before_version = student.session_version
    response = client.post("/api/tenants/leave")
    assert response.status_code == 200, response.get_data(as_text=True)

    db.session.refresh(membership)
    db.session.refresh(student)
    assert membership.status == "inactive"
    assert student.session_version == before_version + 1
    assert recommendation.id is not None
    assert StudentProfile.query.filter_by(user_id=student.id).count() == 1
    assert Recommendation.query.filter_by(student_profile_id=student.student_profile.id).count() == 1

    stale = client.get("/api/auth/me")
    assert stale.status_code == 401
    assert stale.get_json()["error"]["code"] == "session_invalidated"
