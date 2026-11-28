"""Centralised JSON error handling for the REST API."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db


class ApiError(Exception):
    """Application error that maps cleanly onto an HTTP response."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "bad_request",
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.headers = headers or {}

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message}}


def register_error_handlers(app) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        db.session.rollback()
        return jsonify(error.to_dict()), error.status_code, error.headers

    @app.errorhandler(400)
    def handle_400(error):
        return jsonify({"error": {"code": "bad_request", "message": "Invalid request."}}), 400

    @app.errorhandler(401)
    def handle_401(error):
        return (
            jsonify(
                {"error": {"code": "unauthorized", "message": "Authentication is required."}}
            ),
            401,
        )

    @app.errorhandler(403)
    def handle_403(error):
        return (
            jsonify(
                {"error": {"code": "forbidden", "message": "You do not have access to this resource."}}
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_404(error):
        return jsonify({"error": {"code": "not_found", "message": "Resource not found."}}), 404

    @app.errorhandler(405)
    def handle_405(error):
        return (
            jsonify({"error": {"code": "method_not_allowed", "message": "Method not allowed."}}),
            405,
        )

    @app.errorhandler(413)
    def handle_request_too_large(error):
        return (
            jsonify(
                {
                    "error": {
                        "code": "payload_too_large",
                        "message": "The request body is too large.",
                    }
                }
            ),
            413,
        )

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error: IntegrityError):
        db.session.rollback()
        # Raw SQLAlchemy errors can contain request data. Log only the endpoint.
        app.logger.warning(
            "Database integrity error at %s %s", request.method, request.endpoint or request.path
        )
        return (
            jsonify(
                {
                    "error": {
                        "code": "conflict",
                        "message": "The request conflicts with existing data.",
                    }
                }
            ),
            409,
        )

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error: SQLAlchemyError):
        db.session.rollback()
        app.logger.error(
            "Database %s at %s %s",
            type(error).__name__,
            request.method,
            request.endpoint or request.path,
        )
        return (
            jsonify(
                {
                    "error": {
                        "code": "database_error",
                        "message": "A database error occurred. Please try again.",
                    }
                }
            ),
            500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        # ApiError and HTTP exceptions are handled above; anything else is a bug.
        # Never log or return raw exception text: it may contain personal data.
        db.session.rollback()
        app.logger.error(
            "Unhandled %s at %s %s",
            type(error).__name__,
            request.method,
            request.endpoint or request.path,
        )
        return (
            jsonify(
                {
                    "error": {
                        "code": "internal_error",
                        "message": "An unexpected error occurred. Please try again.",
                    }
                }
            ),
            500,
        )
