"""Privileged account bootstrap tests."""

from scripts import create_admin

from app.extensions import db
from app.models import User
from app.utils.errors import ApiError


def test_admin_bootstrap_creates_verified_account(app, monkeypatch):
    monkeypatch.setattr(create_admin, "create_app", lambda: app)
    create_admin.create_account("admin", "Priya Admin", "admin@example.com", "StrongPass1!")
    user = User.query.filter_by(email="admin@example.com").first()
    assert user.role == "admin"
    assert user.is_email_verified is True
    assert user.check_password("StrongPass1!")


def test_counsellor_bootstrap_creates_profile(app, monkeypatch):
    monkeypatch.setattr(create_admin, "create_app", lambda: app)
    create_admin.create_account("counsellor", "Ravi Counsellor", "counsellor@example.com", "StrongPass1!")
    user = User.query.filter_by(email="counsellor@example.com").first()
    assert user.counsellor_profile is not None


def test_bootstrap_rejects_weak_password_and_duplicate(app, monkeypatch):
    monkeypatch.setattr(create_admin, "create_app", lambda: app)
    try:
        create_admin.create_account("admin", "Priya Admin", "admin@example.com", "weak")
    except ApiError as error:
        assert error.code == "weak_password"
    else:
        raise AssertionError("Weak password should be rejected")

    create_admin.create_account("admin", "Priya Admin", "admin@example.com", "StrongPass1!")
    try:
        create_admin.create_account("admin", "Other Admin", "admin@example.com", "StrongPass1!")
    except ApiError as error:
        assert error.code == "email_exists"
    else:
        raise AssertionError("Duplicate email should be rejected")
