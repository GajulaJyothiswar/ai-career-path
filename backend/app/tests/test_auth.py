"""Authentication API tests."""

from app.extensions import db
from app.models import User


VALID_PASSWORD = "StrongPass1!"


def register_payload(email="student@example.com", **overrides):
    payload = {
        "full_name": "Aarav Sharma",
        "email": email,
        "password": VALID_PASSWORD,
        "confirm_password": VALID_PASSWORD,
        "consent_data_collection": True,
    }
    payload.update(overrides)
    return payload


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_registration_rejects_invalid_email_and_weak_password(client):
    assert client.post("/api/auth/register", json=register_payload(email="not-an-email")).status_code == 400
    weak = register_payload(password="simple", confirm_password="simple")
    assert client.post("/api/auth/register", json=weak).status_code == 400


def test_registration_requires_consent_and_rejects_admin_role(client):
    response = client.post(
        "/api/auth/register",
        json=register_payload(consent_data_collection=False),
    )
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "consent_required"

    response = client.post("/api/auth/register", json=register_payload(role="admin"))
    assert response.status_code == 403


def test_registration_verification_login_and_logout(client):
    response = client.post("/api/auth/register", json=register_payload())
    assert response.status_code == 201
    otp = response.get_json()["dev_otp"]

    assert client.post("/api/auth/login", json={"email": "student@example.com", "password": VALID_PASSWORD}).status_code == 403

    bad = client.post("/api/auth/verify-email", json={"email": "student@example.com", "otp": "000000"})
    assert bad.status_code == 400

    verified = client.post("/api/auth/verify-email", json={"email": "student@example.com", "otp": otp})
    assert verified.status_code == 200

    login = client.post("/api/auth/login", json={"email": "student@example.com", "password": VALID_PASSWORD})
    assert login.status_code == 200
    assert login.get_json()["user"]["role"] == "student"

    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_registration_ignores_unused_feedback_consent_field(client):
    response = client.post(
        "/api/auth/register", json=register_payload(consent_feedback=True)
    )
    assert response.status_code == 201
    user = User.query.filter_by(email="student@example.com").one()
    assert not hasattr(user, "consent_feedback")
    assert user.consent_data_collection is True


def test_duplicate_email_is_rejected(client):
    assert client.post("/api/auth/register", json=register_payload()).status_code == 201
    response = client.post("/api/auth/register", json=register_payload())
    assert response.status_code == 409


def test_otp_resend_is_rate_limited(client):
    client.post("/api/auth/register", json=register_payload())
    response = client.post("/api/auth/resend-otp", json={"email": "student@example.com"})
    assert response.status_code == 429


def test_password_reset_flow(client, app):
    client.post("/api/auth/register", json=register_payload())
    user = User.query.filter_by(email="student@example.com").first()
    user.is_email_verified = True
    db.session.commit()

    forgot = client.post("/api/auth/forgot-password", json={"email": "student@example.com"})
    assert forgot.status_code == 200
    token = forgot.get_json()["dev_token"]

    assert client.post("/api/auth/verify-reset-token", json={"token": token}).status_code == 200

    reset = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "NewStrongPass2!", "confirm_password": "NewStrongPass2!"},
    )
    assert reset.status_code == 200
    assert client.post(
        "/api/auth/login",
        json={"email": "student@example.com", "password": "NewStrongPass2!"},
    ).status_code == 200
