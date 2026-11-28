"""Configuration isolation and deployment-hardening tests."""

import pytest

from app import create_app
from app.config import (
    Config,
    DevelopmentConfig,
    ProductionConfig,
    StagingConfig,
    TestingConfig,
    get_config,
)


def _production_app(monkeypatch, **overrides):
    monkeypatch.setenv("DATABASE_URL", "postgresql://pf:pf@db.example.test:5432/pathfinder")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "x" * 64)
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["api.example.test"])
    for name, value in overrides.items():
        monkeypatch.setattr(ProductionConfig, name, value)
    return create_app("production")


def test_config_validation_uses_the_selected_class(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://pf:pf@db.example.test:5432/pathfinder")
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["api.example.test"])

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        ProductionConfig.validate()

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError, match="32 characters"):
        ProductionConfig.validate()

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "production-secret-" + "x" * 48)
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


def test_staging_config_is_isolated(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://pf:pf@db.example.test:5432/pathfinder_staging",
    )
    monkeypatch.setattr(StagingConfig, "SECRET_KEY", "staging-secret-" + "x" * 48)
    monkeypatch.setattr(StagingConfig, "TRUSTED_HOSTS", ["staging.example.test"])

    assert StagingConfig.ENVIRONMENT == "staging"
    assert StagingConfig.DEBUG is False
    assert StagingConfig.TESTING is False
    assert StagingConfig.DEV_OTP_TO_CONSOLE is False
    StagingConfig.validate()


def test_staging_requires_postgresql_and_explicit_guards(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://pf:pf@db.example.test:5432/pathfinder_staging",
    )
    monkeypatch.setattr(StagingConfig, "SECRET_KEY", "staging-secret-" + "x" * 48)
    monkeypatch.setattr(StagingConfig, "TRUSTED_HOSTS", ["staging.example.test"])

    monkeypatch.setenv("DATABASE_URL", "sqlite:///career_path.db")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        StagingConfig.validate()

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://pf:pf@db.example.test:5432/pathfinder_staging",
    )
    monkeypatch.setattr(StagingConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        StagingConfig.validate()

    monkeypatch.setattr(StagingConfig, "SECRET_KEY", "staging-secret-" + "x" * 48)
    monkeypatch.setattr(StagingConfig, "TRUSTED_HOSTS", ["*"])
    with pytest.raises(RuntimeError, match="Wildcard"):
        StagingConfig.validate()


def test_get_config_selects_named_environment(monkeypatch):
    assert get_config("development") is DevelopmentConfig
    assert get_config("staging") is StagingConfig
    assert get_config("testing") is TestingConfig
    assert get_config("production") is ProductionConfig

    monkeypatch.delenv("FLASK_ENV", raising=False)
    assert get_config() is ProductionConfig

    monkeypatch.setenv("FLASK_ENV", "development")
    assert get_config() is DevelopmentConfig

    with pytest.raises(RuntimeError, match="Unknown FLASK_ENV"):
        get_config("unknown")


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


@pytest.mark.parametrize(
    ("attribute", "value", "match"),
    [
        ("TRUSTED_HOSTS", [], "TRUSTED_HOSTS"),
        ("TRUSTED_HOSTS", ["*.example.test"], "Wildcard"),
        ("FORCE_HTTPS", False, "FORCE_HTTPS"),
        ("HSTS_ENABLED", False, "HSTS_ENABLED"),
        ("SESSION_COOKIE_SECURE", False, "secure session"),
        ("DEV_OTP_TO_CONSOLE", True, "DEV_OTP_TO_CONSOLE"),
        ("CORS_ORIGINS", ["*"], "CORS_ORIGINS"),
    ],
)
def test_production_validation_rejects_insecure_settings(monkeypatch, attribute, value, match):
    monkeypatch.setenv("DATABASE_URL", "postgresql://pf:pf@db.example.test:5432/pathfinder")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "x" * 64)
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["api.example.test"])
    monkeypatch.setattr(ProductionConfig, attribute, value)

    with pytest.raises(RuntimeError, match=match):
        ProductionConfig.validate()


def test_production_validation_requires_explicit_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "x" * 64)
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["api.example.test"])

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        ProductionConfig.validate()


def test_production_validation_rejects_non_postgresql_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///career_path.db")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "x" * 64)
    monkeypatch.setattr(ProductionConfig, "TRUSTED_HOSTS", ["api.example.test"])

    with pytest.raises(RuntimeError, match="PostgreSQL"):
        ProductionConfig.validate()

    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://pf:pf@db.example.test:5432/pathfinder"
    )
    ProductionConfig.validate()


def test_security_headers_and_body_limit_are_enforced(app):
    client = app.test_client()
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]

    app.config["MAX_CONTENT_LENGTH"] = 32
    oversized = client.post(
        "/api/auth/login",
        data=b"x" * 64,
        content_type="application/json",
    )
    assert oversized.status_code == 413
    assert oversized.get_json()["error"]["code"] == "payload_too_large"
