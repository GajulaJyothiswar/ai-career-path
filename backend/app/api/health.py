"""Health and smoke-test endpoints."""

from flask import Blueprint, current_app, jsonify
from sqlalchemy import text

from app.extensions import db

bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    """Verify that the API process and its database connection are alive."""
    db.session.execute(text("SELECT 1"))
    return jsonify(
        {
            "status": "ok",
            "service": "AI Career Path API",
            "version": current_app.config["APP_VERSION"],
            "environment": current_app.config["ENVIRONMENT"],
        }
    )
