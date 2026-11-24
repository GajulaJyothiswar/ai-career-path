"""Shared pytest fixtures."""

import pytest
from flask.testing import FlaskClient

from app import create_app
from app.extensions import db


class CsrfAwareClient(FlaskClient):
    """Test client that supplies a valid CSRF header on mutating requests.

    Production clients obtain this token from ``GET /api/auth/csrf``. The
    fixture does the same so existing tests exercise the real CSRF check rather
    than bypassing it. Security tests use ``raw_client`` when they need to
    assert that a missing token is rejected.
    """

    def open(self, *args, **kwargs):
        method = str(kwargs.get("method", "GET")).upper()
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            headers = dict(kwargs.get("headers") or {})
            if "X-CSRF-Token" not in headers:
                token_response = super().open("/api/auth/csrf", method="GET")
                headers["X-CSRF-Token"] = token_response.get_json()["csrfToken"]
            kwargs["headers"] = headers
        return super().open(*args, **kwargs)


@pytest.fixture()
def app():
    application = create_app("testing")
    application.test_client_class = CsrfAwareClient
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def raw_client(app):
    """Client without automatic CSRF headers for negative security tests."""
    app.test_client_class = FlaskClient
    return app.test_client()
