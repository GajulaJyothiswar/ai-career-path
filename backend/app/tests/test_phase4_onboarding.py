"""Phase 4 onboarding, verification, invitation and consent workflow tests."""

from __future__ import annotations

import pytest

from app.extensions import db
from app.models import (
    CounsellorProfile,
    Institution,
    InstitutionInvitation,
    InstitutionMembership,
    PrivacyRequest,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow
from app.services.invitation_service import create_invitation

PASSWORD = "StrongPass1!"


def make_user(email: str, role: str, *, verified: bool = True) -> User:
    user = User(
        full_name=f"Test {role.title()}",
        email=email,
        role=role,
        is_email_verified=verified,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    if role == "student":
        user.student_profile = StudentProfile(user=user)
    elif role == "counsellor":
        user.counsellor_profile = CounsellorProfile(is_active=True)
    db.session.add(user)
    db.session.flush()
    return user


def make_institution(
    code: str, *, status: str = "verified", is_active: bool = True
) -> Institution:
    institution = Institution(
        name=f"Test {code}",
        code=code,
        is_active=is_active,
        verification_status=status,
    )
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
    user_id: int,
    institution_id: int,
    *,
    counsellor_access: bool = True,
    withdrawn: bool = False,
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
        withdrawn_at=utcnow() if withdrawn else None,
    )
    db.session.add(record)
    db.session.flush()
    return record


def login(client, email: str):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.get_data(as_text=True)


def register_school(client, code: str = "phase4-school") -> int:
    response = client.post(
        "/api/admin/institutions",
        json={
            "name": "Phase 4 School",
            "code": code,
            "contact_email": "office@phase4.example",
            "state": "Karnataka",
        },
    )
    assert response.status_code == 201, response.get_data(as_text=True)
    body = response.get_json()["institution"]
    assert body["verification_status"] == "pending"
    assert body["is_usable"] is False
    return body["id"]


def test_institution_registration_starts_pending_and_cannot_be_used(client):
    admin = make_user("reg-admin@example.com", "admin")
    db.session.commit()
    login(client, admin.email)

    institution_id = register_school(client)
    response = client.post(
        "/api/tenants/active", json={"institution_id": institution_id}
    )
    assert response.status_code == 403


def test_global_admin_can_verify_and_assign_institution_admin(client):
    admin = make_user("verify-admin@example.com", "admin")
    db.session.commit()
    login(client, admin.email)
    institution_id = register_school(client, "verify-school")

    review = client.patch(
        f"/api/admin/institutions/{institution_id}/verification",
        json={"verification_status": "verified", "verification_notes": "Documents checked"},
    )
    assert review.status_code == 200, review.get_data(as_text=True)
    assert review.get_json()["institution"]["is_usable"] is True

    grant = client.post(
        f"/api/admin/institutions/{institution_id}/admins",
        json={"email": admin.email},
    )
    assert grant.status_code == 201, grant.get_data(as_text=True)
    assert client.post(
        "/api/tenants/active", json={"institution_id": institution_id}
    ).status_code == 200
    assert client.get("/api/admin/institution/profile").status_code == 200


def test_suspension_revokes_active_tenant_and_sessions(client):
    admin = make_user("suspend-admin@example.com", "admin")
    db.session.commit()
    login(client, admin.email)
    institution_id = register_school(client, "suspend-school")
    client.patch(
        f"/api/admin/institutions/{institution_id}/verification",
        json={"verification_status": "verified"},
    )
    client.post(f"/api/admin/institutions/{institution_id}/admins", json={"email": admin.email})
    client.post("/api/tenants/active", json={"institution_id": institution_id})

    suspended = client.patch(
        f"/api/admin/institutions/{institution_id}/verification",
        json={"verification_status": "suspended"},
    )
    assert suspended.status_code == 200
    # Suspension increments session versions, so the existing cookie is invalid.
    assert client.get("/api/admin/institution/profile").status_code == 401
    client.post("/api/auth/logout")
    login(client, admin.email)
    assert client.get("/api/tenants").get_json()["active_institution_id"] is None


def test_student_invitation_registration_is_single_use_and_consented(client):
    admin = make_user("invite-admin@example.com", "admin")
    school = make_institution("invite-school")
    add_membership(admin.id, school.id, "institution_admin")
    db.session.commit()
    login(client, admin.email)
    client.post("/api/tenants/active", json={"institution_id": school.id})

    created = client.post(
        "/api/admin/institution/invitations",
        json={"email": "newstudent@example.com", "membership_role": "student"},
    )
    assert created.status_code == 201, created.get_data(as_text=True)
    code = created.get_json()["invitation"]["code"]
    listed = client.get("/api/admin/institution/invitations")
    assert "code" not in listed.get_json()["invitations"][0]

    preview = client.get(f"/api/invitations/{code}")
    assert preview.status_code == 200, preview.get_data(as_text=True)
    assert preview.get_json()["invitation"]["email_hint"].startswith("ne")

    client.post("/api/auth/logout")
    registered = client.post(
        f"/api/invitations/{code}/register",
        json={
            "full_name": "New Student",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "school_participation": True,
            "data_sharing": True,
            "counsellor_access": True,
        },
    )
    assert registered.status_code == 201, registered.get_data(as_text=True)
    student = User.query.filter_by(email="newstudent@example.com").one()
    assert student.role == "student"
    assert student.is_email_verified is True
    consent = StudentSchoolConsent.query.filter_by(
        user_id=student.id, institution_id=school.id
    ).one()
    assert consent.is_active is True

    reused = client.post(
        f"/api/invitations/{code}/register",
        json={
            "full_name": "Another Student",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        },
    )
    assert reused.status_code == 400
    assert reused.get_json()["error"]["code"] == "invalid_invitation"


def test_public_invitation_registration_works_without_csrf_header(raw_client):
    admin = make_user("public-invite-admin@example.com", "admin")
    school = make_institution("public-invite-school")
    add_membership(admin.id, school.id, "institution_admin")
    db.session.commit()
    _, code = create_invitation(school.id, "public-new@example.com", "student", admin.id)

    # Anonymous onboarding has no authenticated session, so CSRF is not
    # required. The invitation code, email binding and rate limit are the
    # controls for this public mutation.
    registered = raw_client.post(
        f"/api/invitations/{code}/register",
        json={
            "full_name": "Public New",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "school_participation": True,
            "data_sharing": True,
            "counsellor_access": False,
        },
    )
    assert registered.status_code == 201, registered.get_data(as_text=True)
    assert User.query.filter_by(email="public-new@example.com").one().role == "student"


def test_authenticated_invitation_accept_still_requires_csrf(raw_client):
    admin = make_user("csrf-invite-admin@example.com", "admin")
    school = make_institution("csrf-invite-school")
    joining = make_user("joining@example.com", "student")
    add_membership(admin.id, school.id, "institution_admin")
    db.session.commit()
    _, code = create_invitation(school.id, joining.email, "student", admin.id)

    login(raw_client, joining.email)
    rejected = raw_client.post(f"/api/invitations/{code}/accept", json={})
    assert rejected.status_code == 403
    assert rejected.get_json()["error"]["code"] == "csrf_failed"

    token = raw_client.get("/api/auth/csrf").get_json()["csrfToken"]
    accepted = raw_client.post(
        f"/api/invitations/{code}/accept",
        json={
            "school_participation": True,
            "data_sharing": True,
            "counsellor_access": False,
        },
        headers={"X-CSRF-Token": token},
    )
    assert accepted.status_code == 200, accepted.get_data(as_text=True)


def test_invitation_rejects_admin_role_and_wrong_email(client):
    admin = make_user("role-admin@example.com", "admin")
    school = make_institution("role-school")
    add_membership(admin.id, school.id, "institution_admin")
    db.session.commit()
    login(client, admin.email)
    client.post("/api/tenants/active", json={"institution_id": school.id})

    rejected = client.post(
        "/api/admin/institution/invitations",
        json={"email": "staff@example.com", "membership_role": "institution_admin"},
    )
    assert rejected.status_code == 400

    created = client.post(
        "/api/admin/institution/invitations",
        json={"email": "bound@example.com", "membership_role": "counsellor"},
    )
    code = created.get_json()["invitation"]["code"]
    client.post("/api/auth/logout")

    existing = make_user("other@example.com", "counsellor")
    db.session.commit()
    login(client, existing.email)
    accepted = client.post(f"/api/invitations/{code}/accept", json={})
    assert accepted.status_code in (400, 403)


def test_consent_withdrawal_revokes_counsellor_access(client):
    admin = make_user("consent-admin@example.com", "admin")
    counsellor = make_user("consent-counsellor@example.com", "counsellor")
    student = make_user("consent-student@example.com", "student")
    school = make_institution("consent-school")
    add_membership(admin.id, school.id, "institution_admin")
    add_membership(counsellor.id, school.id, "counsellor")
    add_membership(student.id, school.id, "student")
    consent = add_consent(student.id, school.id)
    assignment = StudentCounsellorAssignment(
        student_profile_id=student.student_profile.id,
        counsellor_profile_id=counsellor.counsellor_profile.id,
        assigned_by_user_id=admin.id,
        institution_id=school.id,
        is_active=True,
    )
    db.session.add(assignment)
    db.session.commit()

    login(client, counsellor.email)
    assert client.get(f"/api/counsellor/students/{student.student_profile.id}").status_code == 200
    client.post("/api/auth/logout")

    login(client, student.email)
    withdrawn = client.post(f"/api/me/consents/{consent.id}/withdraw")
    assert withdrawn.status_code == 200, withdrawn.get_data(as_text=True)
    db.session.refresh(assignment)
    assert assignment.is_active is False

    client.post("/api/auth/logout")
    login(client, counsellor.email)
    assert client.get(f"/api/counsellor/students/{student.student_profile.id}").status_code == 404


def test_counsellor_access_requires_counsellor_consent_flag(client):
    admin = make_user("flag-admin@example.com", "admin")
    counsellor = make_user("flag-counsellor@example.com", "counsellor")
    student = make_user("flag-student@example.com", "student")
    school = make_institution("flag-school")
    add_membership(admin.id, school.id, "institution_admin")
    add_membership(counsellor.id, school.id, "counsellor")
    add_membership(student.id, school.id, "student")
    add_consent(student.id, school.id, counsellor_access=False)
    db.session.add(
        StudentCounsellorAssignment(
            student_profile_id=student.student_profile.id,
            counsellor_profile_id=counsellor.counsellor_profile.id,
            assigned_by_user_id=admin.id,
            institution_id=school.id,
            is_active=True,
        )
    )
    db.session.commit()

    login(client, counsellor.email)
    assert client.get(f"/api/counsellor/students/{student.student_profile.id}").status_code == 404


def test_students_own_privacy_requests_and_admin_review_is_scoped(client):
    admin = make_user("privacy-admin@example.com", "admin")
    student = make_user("privacy-student@example.com", "student")
    outsider = make_user("privacy-outsider@example.com", "student")
    school = make_institution("privacy-school")
    other = make_institution("privacy-other")
    add_membership(admin.id, school.id, "institution_admin")
    add_membership(student.id, school.id, "student")
    add_consent(student.id, school.id)
    add_membership(outsider.id, other.id, "student")
    add_consent(outsider.id, other.id)
    db.session.commit()

    login(client, student.email)
    created = client.post(
        "/api/me/privacy-requests",
        json={"request_type": "access", "institution_id": school.id, "details": "Please export"},
    )
    assert created.status_code == 201, created.get_data(as_text=True)
    request_id = created.get_json()["privacy_request"]["id"]
    assert len(client.get("/api/me/privacy-requests").get_json()["privacy_requests"]) == 1
    client.post("/api/auth/logout")

    login(client, admin.email)
    client.post("/api/tenants/active", json={"institution_id": school.id})
    scoped = client.get("/api/admin/institution/privacy-requests")
    assert [item["id"] for item in scoped.get_json()["privacy_requests"]] == [request_id]
    reviewed = client.patch(
        f"/api/admin/institution/privacy-requests/{request_id}",
        json={"status": "in_progress", "resolution": "Export queued"},
    )
    assert reviewed.status_code == 200, reviewed.get_data(as_text=True)
    assert reviewed.get_json()["privacy_request"]["status"] == "in_progress"


def test_global_admin_without_school_membership_cannot_read_students(client):
    admin = make_user("no-membership-admin@example.com", "admin")
    student = make_user("protected@example.com", "student")
    school = make_institution("protected-school")
    add_membership(student.id, school.id, "student")
    add_consent(student.id, school.id)
    db.session.commit()

    login(client, admin.email)
    assert client.get("/api/admin/students").status_code == 403
    assert client.get(f"/api/admin/students/{student.student_profile.id}").status_code == 403
    assert client.get("/api/admin/institution/summary").status_code == 403


def test_global_admin_cannot_create_admin_invitation_even_with_membership(client):
    admin = make_user("invite-guard@example.com", "admin")
    school = make_institution("invite-guard-school")
    add_membership(admin.id, school.id, "institution_admin")
    db.session.commit()
    login(client, admin.email)
    client.post("/api/tenants/active", json={"institution_id": school.id})

    response = client.post(
        "/api/admin/institution/invitations",
        json={"email": "new-admin@example.com", "membership_role": "institution_admin"},
    )
    assert response.status_code == 400
    assert InstitutionInvitation.query.count() == 0
