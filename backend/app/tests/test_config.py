"""Configuration isolation and deployment-hardening tests."""

import pytest

from app import create_app
from app.config import Config, DevelopmentConfig, ProductionConfig, TestingConfig, get_config


def _production_app(monkeypatch, **overrides):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "test-production-secret")
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", [])
    for name, value in overrides.items():
        monkeypatch.setattr(ProductionConfig, name, value)
    return create_app("production")


def test_config_validation_uses_the_selected_class(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError, match="production"):
        ProductionConfig.validate()

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "production-secret")
    ProductionConfig.validate()


def test_production_config_cannot_enable_development_conveniences():
    assert ProductionConfig.ENVIRONMENT == "production"
    assert ProductionConfig.DEBUG is False
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    assert ProductionConfig.REMEMBER_COOKIE_SECURE is True
    assert ProductionConfig.CSRF_COOKIE_SECURE is True
    assert ProductionConfig.FORCE_HTTPS is True
    assert ProductionConfig.HSTS_ENABLED is True
    assert ProductionConfig.DEV_OTP_TO_CONSOLE is False


def test_development_and_testing_configs_are_isolated():
    assert Config.DEV_OTP_TO_CONSOLE is False
    assert DevelopmentConfig.ENVIRONMENT == "development"
    assert DevelopmentConfig.DEBUG is True
    assert TestingConfig.ENVIRONMENT == "testing"
    assert TestingConfig.TESTING is True
    assert TestingConfig.DEBUG is False
    assert TestingConfig.DEV_OTP_TO_CONSOLE is True
    assert ":memory:" in TestingConfig.SQLALCHEMY_DATABASE_URI
    assert TestingConfig.FORCE_HTTPS is False
    assert TestingConfig.HSTS_ENABLED is False
    assert TestingConfig.TRUST_PROXY_HEADERS is False


def test_get_config_selects_named_environment():
    assert get_config("development") is DevelopmentConfig
    assert get_config("testing") is TestingConfig
    assert get_config("production") is ProductionConfig
    assert get_config("unknown") is Config


def test_production_app_redirects_http_sets_hsts_and_checks_host(monkeypatch):
    app = _production_app(
        monkeypatch,
        TRUSTED_HOSTS=["api.example.test"],
        HSTS_INCLUDE_SUBDOMAINS=True,
        HSTS_PRELOAD=True,
    )
    client = app.test_client()

    redirected = client.get("/", base_url="http://api.example.test")
    assert redirected.status_code == 308
    assert redirected.headers["Location"].startswith("https://api.example.test/")

    secure = client.get("/", base_url="https://api.example.test")
    assert secure.status_code == 200
    assert secure.headers["Strict-Transport-Security"] == (
        "max-age=31536000; includeSubDomains; preload"
    )

    # Flask 3 validates TRUSTED_HOSTS before custom before_request handlers.
    wrong_host = client.get("/", base_url="https://evil.test")
    assert wrong_host.status_code == 400


def test_proxy_headers_are_trusted_only_when_enabled(monkeypatch):
    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.10"}

    untrusted_app = _production_app(monkeypatch, TRUST_PROXY_HEADERS=False)
    untrusted = untrusted_app.test_client().get(
        "/", base_url="http://api.example.test", headers=headers
    )
    assert untrusted.status_code == 308
    assert "Strict-Transport-Security" not in untrusted.headers

    trusted_app = _production_app(monkeypatch, TRUST_PROXY_HEADERS=True)
    trusted = trusted_app.test_client().get(
        "/", base_url="http://api.example.test", headers=headers
    )
    assert trusted.status_code == 200
    assert trusted.headers["Strict-Transport-Security"] == "max-age=31536000"
