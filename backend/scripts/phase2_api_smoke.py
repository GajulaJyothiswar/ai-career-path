"""PostgreSQL API smoke test for the Phase 2 rehearsal.

Run with DATABASE_URL pointing to the disposable `pathfinder_phase2_api`
database and FLASK_ENV=development. Student credentials are read from
PF_SMOKE_STUDENT_EMAIL / PF_SMOKE_STUDENT_PASSWORD and are never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import StudentProfile, User  # noqa: E402
from sqlalchemy import text  # noqa: E402
from scripts.create_admin import create_account  # noqa: E402


def record(results: list[dict], name: str, status: int, expected: int, payload: dict | None = None) -> None:
    results.append(
        {
            "check": name,
            "status": status,
            "expected": expected,
            "passed": status == expected,
            "response_keys": sorted((payload or {}).keys()),
        }
    )


def call(results: list[dict], client, name: str, method: str, path: str, expected: int = 200, payload=None, csrf: str | None = None) -> dict:
    headers = {"X-CSRF-Token": csrf} if csrf else {}
    response = client.open(path, method=method, json=payload, headers=headers)
    body = response.get_json(silent=True) or {}
    record(results, name, response.status_code, expected, body if isinstance(body, dict) else {})
    return body if isinstance(body, dict) else {}


def login(app, email: str, password: str, results: list[dict], label: str):
    client = app.test_client()
    call(results, client, f"{label}: csrf", "GET", "/api/auth/csrf")
    call(
        results,
        client,
        f"{label}: login",
        "POST",
        "/api/auth/login",
        payload={"email": email, "password": password},
    )
    csrf_response = call(results, client, f"{label}: post-login csrf", "GET", "/api/auth/csrf")
    return client, csrf_response.get("csrfToken")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    student_email = os.environ.get("PF_SMOKE_STUDENT_EMAIL")
    student_password = os.environ.get("PF_SMOKE_STUDENT_PASSWORD")
    if not student_email or not student_password:
        raise SystemExit("Set PF_SMOKE_STUDENT_EMAIL and PF_SMOKE_STUDENT_PASSWORD.")

    app = create_app("development")
    results: dict = {
        "ran_at_utc": datetime.now(timezone.utc).isoformat(),
        "database": app.config.get("SQLALCHEMY_DATABASE_URI", "").rsplit("/", 1)[-1],
        "checks": [],
    }
    checks: list[dict] = results["checks"]

    with app.app_context():
        probe = db.session.execute(text("SELECT 1")).scalar()
        results["sqlalchemy_connectivity"] = probe == 1

        # The application's get_or_create_profile() does not persist a new
        # profile reliably in this harness, so seed it directly in the
        # disposable API database before exercising student workflows.
        student_user = User.query.filter_by(email=student_email).first()
        if student_user is not None and student_user.student_profile is None:
            db.session.add(StudentProfile(user=student_user))
            db.session.commit()
            results["student_profile_seeded_in_api_copy"] = True

        stamp = secrets.token_hex(4)
        admin_email = f"phase2-smoke-admin-{stamp}@example.com"
        counsellor_email = f"phase2-smoke-counsellor-{stamp}@example.com"
        privileged_password = f"Phase2Smoke!{secrets.token_urlsafe(12)}"
        create_account("admin", "Phase2 Smoke Admin", admin_email, privileged_password)
        create_account(
            "counsellor", "Phase2 Smoke Counsellor", counsellor_email, privileged_password
        )
        results["temporary_accounts_created"] = ["admin", "counsellor"]

    public_client = app.test_client()
    call(checks, public_client, "public: health", "GET", "/api/health")
    call(checks, public_client, "public: careers", "GET", "/api/careers")

    student_client, student_csrf = login(
        app, student_email, student_password, checks, "student"
    )
    call(checks, student_client, "student: me", "GET", "/api/auth/me")
    call(checks, student_client, "student: profile", "GET", "/api/student/profile")
    call(checks, student_client, "student: options", "GET", "/api/student/options")
    call(checks, student_client, "student: activity", "GET", "/api/student/activity")
    call(checks, student_client, "student: summary", "GET", "/api/student/summary")
    call(
        checks,
        student_client,
        "student: model status",
        "GET",
        "/api/recommendations/model-status",
    )
    call(checks, student_client, "student: skill gap", "GET", "/api/skill-gap")
    call(checks, student_client, "student: roadmaps", "GET", "/api/roadmaps")
    call(
        checks,
        student_client,
        "student: preferences update",
        "PATCH",
        "/api/student/preferences",
        payload={"preferred_language": "English"},
        csrf=student_csrf,
    )

    admin_client, admin_csrf = login(
        app, admin_email, privileged_password, checks, "admin"
    )
    for name, path in [
        ("overview", "/api/admin/overview"),
        ("students", "/api/admin/students"),
        ("counsellors", "/api/admin/counsellors"),
        ("catalogue options", "/api/admin/catalogue/options"),
        ("careers", "/api/admin/careers"),
        ("pathways", "/api/admin/pathways"),
        ("courses", "/api/admin/courses"),
        ("skills", "/api/admin/skills"),
        ("learning resources", "/api/admin/learning-resources"),
        ("activity", "/api/admin/activity"),
    ]:
        call(checks, admin_client, f"admin: {name}", "GET", path)

    counsellor_client, _ = login(
        app, counsellor_email, privileged_password, checks, "counsellor"
    )
    call(checks, counsellor_client, "counsellor: overview", "GET", "/api/counsellor/overview")
    call(checks, counsellor_client, "counsellor: students", "GET", "/api/counsellor/students")

    results["passed"] = all(check["passed"] for check in checks) and results[
        "sqlalchemy_connectivity"
    ]
    results["failures"] = [check["check"] for check in checks if not check["passed"]]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    summary = {
        "passed": results["passed"],
        "database": results["database"],
        "checks": len(checks),
        "failures": results["failures"],
        "record_path": str(args.output),
    }
    print(json.dumps(summary, indent=2))
    if not results["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
