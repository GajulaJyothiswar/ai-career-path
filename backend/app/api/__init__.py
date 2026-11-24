"""API blueprint registration."""

from flask import Blueprint

from .admin import bp as admin_bp
from .auth import bp as auth_bp
from .careers import bp as careers_bp
from .counsellor import bp as counsellor_bp
from .health import bp as health_bp
from .onboarding import admin_bp as onboarding_admin_bp
from .onboarding import invitations_bp, me_bp
from .recommendations import bp as recommendations_bp
from .roadmaps import bp as roadmaps_bp
from .skill_gap import bp as skill_gap_bp
from .student import bp as student_bp
from .tenants import bp as tenants_bp


def register_blueprints(app) -> None:
    api = Blueprint("api", __name__, url_prefix="/api")

    api.register_blueprint(health_bp)
    api.register_blueprint(auth_bp)
    api.register_blueprint(admin_bp)
    api.register_blueprint(onboarding_admin_bp)
    api.register_blueprint(me_bp)
    api.register_blueprint(invitations_bp)
    api.register_blueprint(counsellor_bp)
    api.register_blueprint(student_bp)
    api.register_blueprint(tenants_bp)
    api.register_blueprint(careers_bp)
    api.register_blueprint(recommendations_bp)
    api.register_blueprint(skill_gap_bp)
    api.register_blueprint(roadmaps_bp)

    app.register_blueprint(api)
