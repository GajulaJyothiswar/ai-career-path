"""Environment-driven configuration for the Flask application."""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BACKEND_DIR / "instance"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BACKEND_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    """Base configuration shared by all environments.

    This class is intentionally safe-by-default: it has no secret key and no
    development conveniences. Concrete environments opt in explicitly.
    """

    ENVIRONMENT = "base"
    DEBUG = False
    TESTING = False
    APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")

    # Production and explicit base usage must supply SECRET_KEY. Development
    # and testing classes generate a per-process key instead.
    SECRET_KEY = os.environ.get("SECRET_KEY")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{INSTANCE_DIR / 'career_path.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = _bool("REMEMBER_COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    REMEMBER_COOKIE_DURATION = timedelta(days=30)

    # Custom CSRF protection. The token lives in the signed server-side session;
    # the readable cookie only lets the SPA copy it into the request header.
    CSRF_HEADER_NAME = "X-CSRF-Token"
    CSRF_COOKIE_NAME = "pf_csrf_token"
    CSRF_COOKIE_HTTPONLY = False
    CSRF_COOKIE_SAMESITE = "Lax"
    CSRF_COOKIE_SECURE = False

    # Deployment controls. Proxy headers are ignored unless explicitly trusted.
    TRUST_PROXY_HEADERS = _bool("TRUST_PROXY_HEADERS", False)
    # Flask 3 rejects unknown Host headers when this list is non-empty.
    TRUSTED_HOSTS = [
        host.strip().lower()
        for host in os.environ.get("TRUSTED_HOSTS", "").split(",")
        if host.strip()
    ]
    FORCE_HTTPS = _bool("FORCE_HTTPS", False)
    HSTS_ENABLED = _bool("HSTS_ENABLED", False)
    HSTS_MAX_AGE = _int("HSTS_MAX_AGE", 31536000)
    HSTS_INCLUDE_SUBDOMAINS = _bool("HSTS_INCLUDE_SUBDOMAINS", False)
    HSTS_PRELOAD = _bool("HSTS_PRELOAD", False)

    # (limit, window_seconds) per rate-limit bucket. Overridden in testing.
    RATE_LIMITS = {
        "login_email": (5, 900),
        "login_ip": (30, 900),
        "register_ip": (5, 3600),
        "verify_email_ip": (10, 900),
        "verify_email_email": (10, 900),
        "resend_otp_ip": (10, 3600),
        "resend_otp_email": (5, 3600),
        "forgot_password_ip": (5, 3600),
        "forgot_password_email": (3, 3600),
        "reset_token_ip": (10, 900),
    }

    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = _int("MAIL_PORT", 587)
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
    MAIL_USE_SSL = _bool("MAIL_USE_SSL", False)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER") or MAIL_USERNAME

    OTP_EXPIRY_MINUTES = _int("OTP_EXPIRY_MINUTES", 10)
    OTP_RESEND_COOLDOWN_SECONDS = _int("OTP_RESEND_COOLDOWN_SECONDS", 60)
    OTP_MAX_ATTEMPTS = _int("OTP_MAX_ATTEMPTS", 5)
    DEV_OTP_TO_CONSOLE = False
    PASSWORD_RESET_EXPIRY_MINUTES = _int("PASSWORD_RESET_EXPIRY_MINUTES", 30)

    ML_DIR = Path(__file__).resolve().parent / "ml"
    MODEL_DIR = ML_DIR / "models"
    DATA_DIR = ML_DIR / "data"
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate(cls) -> None:
        """Validate the selected configuration, not the base class."""
        if not cls.SECRET_KEY:
            raise RuntimeError(
                f"SECRET_KEY must be set in the environment when "
                f"FLASK_ENV is '{cls.ENVIRONMENT}'."
            )


class DevelopmentConfig(Config):
    """Local demo configuration. Convenience output is opt-in via env var."""

    ENVIRONMENT = "development"
    DEBUG = True
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DEV_OTP_TO_CONSOLE = _bool("DEV_OTP_TO_CONSOLE", False)


class TestingConfig(Config):
    """Deterministic in-memory configuration used by automated tests."""

    ENVIRONMENT = "testing"
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    # CSRF and rate limiting remain active in tests; the client fixture supplies
    # the CSRF header and these generous limits prevent unrelated tests from
    # throttling each other. Dedicated tests monkeypatch tighter values.
    RATE_LIMITS = {name: (1000, 60) for name in Config.RATE_LIMITS}
    # Tests require the one-time OTP/token to complete flows deterministically.
    DEV_OTP_TO_CONSOLE = True


class ProductionConfig(Config):
    """Production configuration. No development fallback is permitted here."""

    ENVIRONMENT = "production"
    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    FORCE_HTTPS = _bool("FORCE_HTTPS", True)
    HSTS_ENABLED = _bool("HSTS_ENABLED", True)
    # Forced off even if DEV_OTP_TO_CONSOLE is set in the environment.
    DEV_OTP_TO_CONSOLE = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None):
    selected = name or os.environ.get("FLASK_ENV", "development")
    return CONFIG_MAP.get(str(selected).lower(), Config)
