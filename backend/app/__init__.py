"""Flask application factory."""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from flask import Flask, jsonify, redirect, request, session
from flask_login import LoginManager, logout_user
from werkzeug.middleware.proxy_fix import ProxyFix

from .api import register_blueprints
from .config import INSTANCE_DIR, get_config
from .extensions import cors, db, login_manager, mail, migrate
from .utils.csrf import csrf_protect, refresh_csrf_cookie
from .utils.errors import ApiError, register_error_handlers


def create_app(config_name: str | None = None) -> Flask:
    config = get_config(config_name)
    config.validate()

    app = Flask(
    __name__,
    instance_path=str(INSTANCE_DIR),
    instance_relative_config=False,
)
    app.config.from_object(config)

    if app.config.get("TRUST_PROXY_HEADERS"):
        # Only enable this behind a reverse proxy that overwrites (not appends)
        # X-Forwarded-* headers. Otherwise a client can spoof scheme or IP.
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1, x_prefix=1
        )

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)
    cors.init_app(
        app,
        origins=app.config["CORS_ORIGINS"],
        supports_credentials=True,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
    )
    login_manager.init_app(app)
    login_manager.login_view = None

    @login_manager.user_loader
    def load_user(user_id: str):
        # Imported lazily to avoid a circular import during application setup.
        from .models import User

        return db.session.get(User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify({"error": {"code": "unauthorized", "message": "Authentication is required."}}), 401

    # Flask 3 enforces TRUSTED_HOSTS before any view or before_request handler.
    @app.before_request
    def redirect_to_https():
        if app.config.get("FORCE_HTTPS") and not request.is_secure:
            parts = urlsplit(request.url)
            return redirect(
                urlunsplit(("https", parts.netloc, parts.path, parts.query, parts.fragment)),
                code=308,
            )

    @app.before_request
    def invalidate_stale_sessions():
        """Reject sessions created before the latest credential change.

        Read the user id and version from the signed session instead of
        ``current_user``. Flask-Login caches the current user on the app
        context, which can outlive an individual request in test clients and
        would otherwise make a fresh session look authenticated.
        """
        from .models import User

        user_id = session.get("_user_id")
        if not user_id:
            return
        user = db.session.get(User, int(user_id))
        if user is None:
            return
        expected = session.get("_session_version", 0)
        if expected != user.session_version:
            logout_user()
            session.clear()
            raise ApiError(
                "Your session was invalidated. Please sign in again.",
                401,
                "session_invalidated",
            )

    @app.before_request
    def validate_active_institution():
        from .services.tenant_context import validate_request_tenant

        validate_request_tenant()

    @app.before_request
    def enforce_csrf():
        csrf_protect()

    @app.after_request
    def sync_csrf_cookie(response):
        return refresh_csrf_cookie(response)

    @app.after_request
    def add_hsts_header(response):
        if not (app.config.get("HSTS_ENABLED") and request.is_secure):
            return response
        value = f"max-age={int(app.config.get('HSTS_MAX_AGE', 31536000))}"
        if app.config.get("HSTS_INCLUDE_SUBDOMAINS"):
            value += "; includeSubDomains"
        if app.config.get("HSTS_PRELOAD"):
            value += "; preload"
        response.headers.setdefault("Strict-Transport-Security", value)
        return response

    @app.after_request
    def add_security_headers(response):
        if not app.config.get("SECURITY_HEADERS_ENABLED", True):
            return response
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        return response

    # Import models so Flask-Migrate can discover every table.
    from . import models  # noqa: F401

    register_blueprints(app)
    register_error_handlers(app)

    @app.get("/")
    def index():
        return jsonify(
            {
                "service": "AI Career Path API",
                "health": "/api/health",
            }
        )

    if not app.debug and not app.testing:
        logging.basicConfig(level=logging.INFO)

    app.logger.info("Application initialised (%s)", app.config["ENVIRONMENT"])
    return app
