"""Security regression tests: CSRF, rate limits, reset tokens and RBAC."""

from __future__ import annotations

from datetime import timedelta

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import (
    CounsellorProfile,
    Institution,
    InstitutionMembership,
    PasswordResetToken,
    StudentProfile,
    User,
)
from app.services.auth_service import token_digest, utcnow

PASSWORD = "StrongPass1!"


def register_student(client, email: str = "student@example.com") -> str:
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Security Student",
            "email": email,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    assert response.status_code == 201
    otp = response.get_json()["dev_otp"]
    assert client.post("/api/auth/verify-email", json={"email": email, "otp": otp}).status_code == 200
    return otp


def login(client, email: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def create_user(email: str, role: str, **extra) -> User:
    user = User(
        full_name=f"Test {role.title()}",
        email=email,
        role=role,
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
        **extra,
    )
    user.set_password(PASSWORD)
    if role == "counsellor":
        user.counsellor_profile = CounsellorProfile(is_active=True)
        institution = Institution.query.filter_by(code="security-school").first()
        if institution is None:
            institution = Institution(
                name="Security School", code="security-school", is_active=True
            )
            db.session.add(institution)
            db.session.flush()
        user.institution_memberships.append(
            InstitutionMembership(
                institution_id=institution.id,
                membership_role="counsellor",
                status="active",
            )
        )
    if role == "student":
        user.student_profile = StudentProfile(user=user)
    db.session.add(user)
    db.session.commit()
    return user


def test_csrf_token_is_required_for_authenticated_mutations(raw_client):
    register_student(raw_client)
    assert login(raw_client, "student@example.com").status_code == 200

    response = raw_client.patch("/api/student/profile", json={"state": "Karnataka"})
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "csrf_failed"

    invalid = raw_client.patch(
        "/api/student/profile",
        json={"state": "Karnataka"},
        headers={"X-CSRF-Token": "not-the-session-token"},
    )
    assert invalid.status_code == 403
    assert invalid.get_json()["error"]["code"] == "csrf_failed"

    token = raw_client.get("/api/auth/csrf").get_json()["csrfToken"]
    accepted = raw_client.patch(
        "/api/student/profile",
        json={"state": "Karnataka"},
        headers={"X-CSRF-Token": token},
    )
    assert accepted.status_code == 200


def test_csrf_protection_does_not_block_public_auth_flows(raw_client):
    response = raw_client.post(
        "/api/auth/register",
        json={
            "full_name": "Public Flow",
            "email": "public@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    assert response.status_code == 201
    otp = response.get_json()["dev_otp"]
    assert raw_client.post(
        "/api/auth/verify-email", json={"email": "public@example.com", "otp": otp}
    ).status_code == 200
    assert login(raw_client, "public@example.com").status_code == 200


def test_login_is_rate_limited_per_email(app, client):
    limits = dict(app.config["RATE_LIMITS"])
    limits["login_email"] = (2, 60)
    app.config["RATE_LIMITS"] = limits

    for _ in range(2):
        response = login(client, "nobody@example.com", "WrongPass1!")
        assert response.status_code == 401

    limited = login(client, "nobody@example.com", "WrongPass1!")
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "rate_limited"
    assert int(limited.headers["Retry-After"]) >= 1


def test_registration_is_rate_limited_per_ip(app, client):
    limits = dict(app.config["RATE_LIMITS"])
    limits["register_ip"] = (1, 60)
    app.config["RATE_LIMITS"] = limits

    for index in range(2):
        response = client.post(
            "/api/auth/register",
            json={
                "full_name": "Rate Limited",
                "email": f"rate-{index}@example.com",
                "password": PASSWORD,
                "confirm_password": PASSWORD,
                "consent_data_collection": True,
            },
        )
        if index == 0:
            assert response.status_code == 201
        else:
            assert response.status_code == 429
            assert response.headers.get("Retry-After")


@pytest.mark.parametrize(
    ("bucket", "method", "path", "payload"),
    [
        ("resend_otp_email", "post", "/api/auth/resend-otp", {"email": "nobody@example.com"}),
        ("verify_email_email", "post", "/api/auth/verify-email", {"email": "nobody@example.com", "otp": "000000"}),
        ("forgot_password_email", "post", "/api/auth/forgot-password", {"email": "nobody@example.com"}),
        ("reset_token_ip", "post", "/api/auth/verify-reset-token", {"token": "x" * 40}),
        ("reset_token_ip", "post", "/api/auth/reset-password", {"token": "x" * 40, "new_password": PASSWORD, "confirm_password": PASSWORD}),
    ],
)
def test_other_sensitive_endpoints_are_rate_limited(app, client, bucket, method, path, payload):
    limits = dict(app.config["RATE_LIMITS"])
    limits[bucket] = (2, 60)
    app.config["RATE_LIMITS"] = limits

    for _ in range(2):
        if method == "get":
            assert client.get(path).status_code != 429
        else:
            assert getattr(client, method)(path, json=payload).status_code != 429

    limited = getattr(client, method)(path, json=payload)
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "rate_limited"


def test_reset_token_is_hashed_expiring_and_single_use(app, client):
    register_student(client)
    user = User.query.filter_by(email="student@example.com").one()
    user.is_email_verified = True
    db.session.commit()

    first = client.post("/api/auth/forgot-password", json={"email": user.email})
    first_token = first.get_json()["dev_token"]
    records = PasswordResetToken.query.filter_by(user_id=user.id).all()
    assert len(records) == 1
    assert records[0].token_hash == token_digest(first_token)
    assert first_token not in records[0].token_hash
    assert records[0].expires_at is not None
    assert client.post("/api/auth/verify-reset-token", json={"token": first_token}).status_code == 200

    second = client.post("/api/auth/forgot-password", json={"email": user.email})
    second_token = second.get_json()["dev_token"]
    assert second_token != first_token
    assert PasswordResetToken.query.filter_by(user_id=user.id, consumed_at=None).count() == 1
    assert client.post("/api/auth/verify-reset-token", json={"token": first_token}).status_code == 400

    # A second unconsumed token inserted directly must also be invalidated after
    # a successful reset, proving all tokens are revoked rather than just one.
    extra_hash = token_digest("extra-valid-reset-token-0123456789")
    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=extra_hash,
            expires_at=utcnow() + timedelta(minutes=30),
        )
    )
    db.session.commit()

    reset = client.post(
        "/api/auth/reset-password",
        json={
            "token": second_token,
            "new_password": "NewStrongPass1!",
            "confirm_password": "NewStrongPass1!",
        },
    )
    assert reset.status_code == 200
    assert all(record.consumed_at is not None for record in PasswordResetToken.query.filter_by(user_id=user.id).all())
    assert client.post("/api/auth/verify-reset-token", json={"token": second_token}).status_code == 400

    db.session.refresh(user)
    assert user.session_version == 1
    assert login(client, user.email, PASSWORD).status_code == 401
    assert login(client, user.email, "NewStrongPass1!").status_code == 200


def test_expired_reset_token_is_consumed(app, client):
    register_student(client)
    user = User.query.filter_by(email="student@example.com").one()
    user.is_email_verified = True
    db.session.commit()
    app.config["PASSWORD_RESET_EXPIRY_MINUTES"] = -1

    response = client.post("/api/auth/forgot-password", json={"email": user.email})
    token = response.get_json()["dev_token"]
    assert client.post("/api/auth/verify-reset-token", json={"token": token}).status_code == 400
    record = PasswordResetToken.query.filter_by(user_id=user.id).one()
    assert record.consumed_at is not None


def test_forgot_password_validates_email_and_does_not_expose_unknown_accounts(client):
    malformed = client.post("/api/auth/forgot-password", json={"email": "not-an-email"})
    assert malformed.status_code == 400
    assert malformed.get_json()["error"]["code"] == "validation_error"

    wrong_type = client.post("/api/auth/forgot-password", json={"email": ["a@example.com"]})
    assert wrong_type.status_code == 400

    unknown = client.post("/api/auth/forgot-password", json={"email": "missing@example.com"})
    assert unknown.status_code == 200
    assert "dev_token" not in unknown.get_json()
    assert "instructions" in unknown.get_json()["message"].lower()
    assert PasswordResetToken.query.count() == 0


def test_consumed_reset_token_cannot_be_reused_for_another_password(client):
    register_student(client)
    user = User.query.filter_by(email="student@example.com").one()
    user.is_email_verified = True
    db.session.commit()
    token = client.post("/api/auth/forgot-password", json={"email": user.email}).get_json()["dev_token"]

    first = client.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "new_password": "FirstReset1!",
            "confirm_password": "FirstReset1!",
        },
    )
    assert first.status_code == 200

    replay = client.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "new_password": "SecondReset2!",
            "confirm_password": "SecondReset2!",
        },
    )
    assert replay.status_code == 400
    assert replay.get_json()["error"]["code"] == "invalid_token"
    assert login(client, user.email, "FirstReset1!").status_code == 200
    assert login(client, user.email, "SecondReset2!").status_code == 401


def test_expired_reset_token_cannot_be_used_for_password_reset(app, client):
    register_student(client)
    user = User.query.filter_by(email="student@example.com").one()
    user.is_email_verified = True
    db.session.commit()
    app.config["PASSWORD_RESET_EXPIRY_MINUTES"] = -1
    token = client.post("/api/auth/forgot-password", json={"email": user.email}).get_json()["dev_token"]

    reset = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "ExpiredReset1!", "confirm_password": "ExpiredReset1!"},
    )
    assert reset.status_code == 400
    assert reset.get_json()["error"]["code"] == "invalid_token"
    assert PasswordResetToken.query.filter_by(user_id=user.id).one().consumed_at is not None
    assert login(client, user.email, PASSWORD).status_code == 200
    assert login(client, user.email, "ExpiredReset1!").status_code == 401


def test_password_reset_invalidates_existing_sessions(app, client):
    register_student(client)
    user = User.query.filter_by(email="student@example.com").one()
    user.is_email_verified = True
    db.session.commit()
    assert login(client, user.email).status_code == 200

    # A plain client represents a second browser with its own session cookie.
    app.test_client_class = FlaskClient
    other_session = app.test_client()
    assert login(other_session, user.email).status_code == 200
    assert other_session.get("/api/auth/me").status_code == 200

    token = client.post("/api/auth/forgot-password", json={"email": user.email}).get_json()["dev_token"]
    assert client.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "new_password": "SessionSafe1!",
            "confirm_password": "SessionSafe1!",
        },
    ).status_code == 200

    assert client.get("/api/auth/me").status_code == 401
    stale = other_session.get("/api/auth/me")
    assert stale.status_code == 401
    assert stale.get_json()["error"]["code"] == "session_invalidated"


def test_csrf_token_rotates_on_login(raw_client):
    pre_login_token = raw_client.get("/api/auth/csrf").get_json()["csrfToken"]
    register_student(raw_client)
    assert login(raw_client, "student@example.com").status_code == 200

    rejected = raw_client.patch(
        "/api/student/profile",
        json={"state": "Karnataka"},
        headers={"X-CSRF-Token": pre_login_token},
    )
    assert rejected.status_code == 403
    assert rejected.get_json()["error"]["code"] == "csrf_failed"

    new_token = raw_client.get("/api/auth/csrf").get_json()["csrfToken"]
    assert new_token != pre_login_token
    accepted = raw_client.patch(
        "/api/student/profile",
        json={"state": "Karnataka"},
        headers={"X-CSRF-Token": new_token},
    )
    assert accepted.status_code == 200


def test_verify_email_does_not_disclose_account_details(client):
    registered = client.post(
        "/api/auth/register",
        json={
            "full_name": "Private Student",
            "email": "private@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
            "consent_data_collection": True,
        },
    )
    assert registered.status_code == 201
    otp = registered.get_json()["dev_otp"]

    verified = client.post(
        "/api/auth/verify-email", json={"email": "private@example.com", "otp": otp}
    )
    assert verified.status_code == 200
    assert "user" not in verified.get_json()
    assert "full_name" not in verified.get_json()
    assert "private@example.com" not in verified.get_json()["message"]


def test_reset_token_verification_is_post_only(client):
    response = client.get("/api/auth/verify-reset-token?token=secret-token")
    assert response.status_code == 405
    assert response.get_json()["error"]["code"] == "method_not_allowed"


@pytest.mark.parametrize(
    ("role", "allowed", "forbidden"),
    [
        ("student", "/api/student/profile", ["/api/admin/overview", "/api/counsellor/overview"]),
        ("admin", "/api/admin/overview", ["/api/student/profile", "/api/counsellor/overview"]),
        ("counsellor", "/api/counsellor/overview", ["/api/student/profile", "/api/admin/overview"]),
    ],
)
def test_role_based_access_control(client, role, allowed, forbidden):
    email = f"{role}@example.com"
    create_user(email, role)
    assert login(client, email).status_code == 200
    assert client.get(allowed).status_code == 200
    for path in forbidden:
        response = client.get(path)
        assert response.status_code == 403
        assert response.get_json()["error"]["code"] == "forbidden"


def test_protected_endpoints_require_authentication(client):
    for path in (
        "/api/student/profile",
        "/api/admin/overview",
        "/api/counsellor/overview",
        "/api/recommendations",
        "/api/roadmaps",
        "/api/skill-gap",
    ):
        response = client.get(path)
        assert response.status_code == 401
        assert response.get_json()["error"]["code"] == "unauthorized"
