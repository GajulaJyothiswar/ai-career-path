"""Controlled staging verification against the PostgreSQL staging database.

Run with FLASK_ENV=staging and DATABASE_URL pointing only at the staging
database. Credentials are supplied through environment variables and are never
printed or written to the evidence file.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

import sqlalchemy as sa

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    Career,
    Institution,
    InstitutionMembership,
    LearningRoadmap,
    Recommendation,
    StudentFeedback,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow  # noqa: E402
from scripts.create_admin import create_account  # noqa: E402


QUESTIONNAIRE = {
    "age": 16,
    "state": "Karnataka",
    "district": "Bengaluru",
    "preferred_language": "English",
    "tenth_percentage": 82.5,
    "education_board": "CBSE",
    "school_type": "Private",
    "interests": ["Computers and Technology", "Mathematics"],
    "strengths": ["Logical thinking", "Problem-solving"],
    "skills": [
        {"name": "Communication", "proficiency": "intermediate"},
        {"name": "Logical thinking", "proficiency": "advanced"},
    ],
    "learning_preference": "practical",
    "higher_education_interest": "Yes",
    "preferred_study_duration": "2-3 years",
    "budget_preference": "Moderate",
    "preferred_study_location": "Within my state",
    "willing_to_relocate": False,
}


def check(checks: list[dict], name: str, passed: bool, detail: dict | None = None) -> bool:
    entry = {"check": name, "passed": bool(passed)}
    if detail is not None:
        entry["detail"] = detail
    checks.append(entry)
    return bool(passed)


def call(
    checks: list[dict],
    client,
    name: str,
    method: str,
    path: str,
    expected: int = 200,
    payload: dict | None = None,
    csrf: str | None = None,
) -> dict:
    headers = {"X-CSRF-Token": csrf} if csrf else {}
    response = client.open(path, method=method, json=payload, headers=headers)
    body = response.get_json(silent=True) or {}
    check(
        checks,
        name,
        response.status_code == expected,
        {"status": response.status_code, "expected": expected},
    )
    return body if isinstance(body, dict) else {}


def login(app, email: str, password: str, checks: list[dict], label: str):
    client = app.test_client()
    call(checks, client, f"{label}: csrf", "GET", "/api/auth/csrf")
    call(
        checks,
        client,
        f"{label}: login",
        "POST",
        "/api/auth/login",
        payload={"email": email, "password": password},
    )
    csrf_response = call(checks, client, f"{label}: post-login csrf", "GET", "/api/auth/csrf")
    return client, csrf_response.get("csrfToken")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url.startswith("postgresql+psycopg://"):
        raise SystemExit("Staging verification requires a postgresql+psycopg:// DATABASE_URL.")
    if os.environ.get("FLASK_ENV", "").lower() != "staging":
        raise SystemExit("Staging verification requires FLASK_ENV=staging.")

    student_email = os.environ.get("PF_STAGING_STUDENT_EMAIL")
    student_password = os.environ.get("PF_STAGING_STUDENT_PASSWORD")
    if not student_email or not student_password:
        raise SystemExit(
            "Set PF_STAGING_STUDENT_EMAIL and PF_STAGING_STUDENT_PASSWORD for the migrated fixture student."
        )

    url = sa.engine.make_url(database_url)
    if url.database != "pathfinder_staging":
        raise SystemExit(
            f"Refusing to verify database '{url.database}'; staging verification targets pathfinder_staging only."
        )

    app = create_app("staging")
    checks: list[dict] = []
    results: dict = {
        "ran_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": "staging",
        "database": url.database,
        "host": url.host,
        "checks": checks,
    }

    stamp = secrets.token_hex(4)
    admin_email = f"staging-verify-admin-{stamp}@example.com"
    counsellor_email = f"staging-verify-counsellor-{stamp}@example.com"
    privileged_password = f"StagingVerify1!{secrets.token_urlsafe(12)}"
    create_account("admin", "Staging Verify Admin", admin_email, privileged_password)
    create_account(
        "counsellor", "Staging Verify Counsellor", counsellor_email, privileged_password
    )
    results["temporary_accounts_created"] = ["admin", "counsellor"]

    with app.app_context():
        probe = db.session.execute(sa.text("SELECT 1")).scalar()
        check(checks, "postgresql: SELECT 1", probe == 1)

        # Phase 3 requires an active institution membership for privileged
        # student-data endpoints. The temporary accounts and migrated student
        # are joined to one staging school for this workflow run.
        institution = Institution.query.filter_by(code="staging-verify-school").first()
        if institution is None:
            institution = Institution(
                name="Staging Verify School",
                code="staging-verify-school",
                is_active=True,
                verification_status="verified",
            )
            db.session.add(institution)
            db.session.flush()
        elif institution.verification_status != "verified":
            # The harness only targets a locally verified staging fixture.
            institution.verification_status = "verified"
            db.session.flush()
        for account_email, membership_role in (
            (admin_email, "institution_admin"),
            (counsellor_email, "counsellor"),
            (student_email, "student"),
        ):
            account = User.query.filter_by(email=account_email).first()
            if account is None:
                continue
            existing = InstitutionMembership.query.filter_by(
                user_id=account.id,
                institution_id=institution.id,
                membership_role=membership_role,
            ).first()
            if existing is None:
                db.session.add(
                    InstitutionMembership(
                        user_id=account.id,
                        institution_id=institution.id,
                        membership_role=membership_role,
                        status="active",
                    )
                )
            if membership_role == "student":
                consent = StudentSchoolConsent.query.filter_by(
                    user_id=account.id, institution_id=institution.id, withdrawn_at=None
                ).first()
                if consent is None:
                    db.session.add(
                        StudentSchoolConsent(
                            user_id=account.id,
                            institution_id=institution.id,
                            school_participation=True,
                            data_sharing=True,
                            counsellor_access=True,
                            guardian_required=False,
                            guardian_consent=False,
                            granted_at=utcnow(),
                        )
                    )
        db.session.commit()
        institution_id = institution.id

        migrated_user = User.query.filter_by(email=student_email).first()
        student_user_id = migrated_user.id if migrated_user else None
        check(checks, "migrated student exists", migrated_user is not None)
        if student_user_id is None:
            _write_results(args.output, results)
            raise SystemExit("Migrated student not found in staging database.")

        profile_before = StudentProfile.query.filter_by(user_id=student_user_id).first()
        check(
            checks,
            "profile baseline belongs to the fixture student",
            profile_before is None or profile_before.user_id == student_user_id,
            {"present": profile_before is not None},
        )

        active_career = Career.query.filter_by(is_active=True).first()
        career_id = active_career.id if active_career else None
        check(checks, "active career catalogue available", active_career is not None)
        if career_id is None:
            _write_results(args.output, results)
            raise SystemExit("No active career found in staging database.")

    student_client, student_csrf = login(
        app, student_email, student_password, checks, "student"
    )
    me = call(checks, student_client, "student: me", "GET", "/api/auth/me")
    check(
        checks,
        "student: identity",
        (me.get("user") or {}).get("email") == student_email,
    )

    consent_body = call(checks, student_client, "phase4: student consents", "GET", "/api/me/consents")
    check(
        checks,
        "phase4: active school consent exists",
        any(
            item.get("is_active") is True and item.get("institution_id") == institution_id
            for item in consent_body.get("consents") or []
        ),
    )
    privacy_request = call(
        checks,
        student_client,
        "phase4: create student privacy request",
        "POST",
        "/api/me/privacy-requests",
        expected=201,
        payload={"request_type": "access", "institution_id": institution_id, "details": "Staging access check."},
        csrf=student_csrf,
    )
    check(
        checks,
        "phase4: privacy request owned by student",
        (privacy_request.get("privacy_request") or {}).get("user_id") == student_user_id,
    )
    my_requests = call(checks, student_client, "phase4: list own privacy requests", "GET", "/api/me/privacy-requests")
    check(checks, "phase4: own privacy request visible", len(my_requests.get("privacy_requests") or []) >= 1)

    profile_body = call(
        checks, student_client, "student: profile creates missing profile", "GET", "/api/student/profile"
    )
    profile_id = (profile_body.get("profile") or {}).get("id")
    check(checks, "student: profile id returned", profile_id is not None)

    repeat_body = call(checks, student_client, "student: profile reuses row", "GET", "/api/student/profile")
    check(
        checks,
        "student: same profile reused",
        (repeat_body.get("profile") or {}).get("id") == profile_id,
    )

    with app.app_context():
        count = StudentProfile.query.filter_by(user_id=student_user_id).count()
        check(checks, "database: exactly one student profile", count == 1, {"count": count})
        profile = db.session.get(StudentProfile, profile_id)
        check(
            checks,
            "database: profile-user relationship",
            profile is not None and profile.user_id == student_user_id and profile.user is not None,
        )

    updated = call(
        checks,
        student_client,
        "student: profile update",
        "PATCH",
        "/api/student/profile",
        payload={"district": "Staging Verification"},
        csrf=student_csrf,
    )
    check(
        checks,
        "student: update reflected",
        (updated.get("profile") or {}).get("district") == "Staging Verification",
    )
    reread = call(checks, student_client, "student: profile read-back", "GET", "/api/student/profile")
    check(
        checks,
        "database: update persisted",
        (reread.get("profile") or {}).get("district") == "Staging Verification",
    )

    questionnaire = call(
        checks,
        student_client,
        "student: questionnaire",
        "POST",
        "/api/student/questionnaire",
        payload=QUESTIONNAIRE,
        csrf=student_csrf,
    )
    qprofile = questionnaire.get("profile") or {}
    check(checks, "student: onboarding completed", qprofile.get("onboarding_completed") is True)
    check(checks, "student: interest relationships", len(qprofile.get("interests") or []) >= 2)
    check(checks, "student: strength relationships", len(qprofile.get("strengths") or []) >= 2)
    check(checks, "student: skill relationships", len(qprofile.get("skills") or []) >= 2)

    recommendations = call(
        checks,
        student_client,
        "student: generate recommendations",
        "POST",
        "/api/recommendations/generate?limit=4",
        csrf=student_csrf,
    )
    recs = recommendations.get("recommendations") or []
    check(checks, "recommendations: generated", len(recs) >= 3, {"count": len(recs)})
    recommendation_id = recs[0].get("id") if recs else None
    check(checks, "recommendations: id returned", recommendation_id is not None)

    if recommendation_id is not None:
        saved = call(
            checks,
            student_client,
            "recommendations: save update",
            "PATCH",
            f"/api/recommendations/{recommendation_id}/save",
            payload={"is_saved": True},
            csrf=student_csrf,
        )
        check(
            checks,
            "recommendations: saved flag persisted",
            (saved.get("recommendation") or {}).get("is_saved") is True,
        )

        call(
            checks,
            student_client,
            "recommendations: consented feedback",
            "POST",
            f"/api/recommendations/{recommendation_id}/feedback",
            payload={
                "consent_given": True,
                "rating": 5,
                "was_useful": True,
                "comment": "Staging verification feedback.",
            },
            csrf=student_csrf,
        )

        listed = call(
            checks,
            student_client,
            "recommendations: list persisted rows",
            "GET",
            "/api/recommendations",
        )
        check(
            checks,
            "recommendations: list non-empty",
            len(listed.get("recommendations") or []) >= 1,
        )

        with app.app_context():
            feedback = (
                StudentFeedback.query.filter_by(
                    student_profile_id=profile_id, recommendation_id=recommendation_id
                ).first()
            )
            check(
                checks,
                "database: feedback relationship",
                feedback is not None and feedback.career_id is not None,
            )
            saved_row = db.session.get(Recommendation, recommendation_id)
            check(
                checks,
                "database: recommendation belongs to profile",
                saved_row is not None and saved_row.student_profile_id == profile_id,
            )

    roadmap_response = call(
        checks,
        student_client,
        "student: generate roadmap",
        "POST",
        "/api/roadmaps/generate",
        payload={"career_id": career_id},
        csrf=student_csrf,
    )
    roadmap = roadmap_response.get("roadmap") or {}
    roadmap_id = roadmap.get("id")
    tasks = roadmap.get("tasks") or []
    check(
        checks,
        "roadmap: created or reused",
        roadmap_response.get("created") in (True, False),
        {"created": roadmap_response.get("created")},
    )
    check(checks, "roadmap: tasks generated", len(tasks) > 0, {"count": len(tasks)})
    check(checks, "roadmap: id returned", roadmap_id is not None)

    if roadmap_id is not None:
        call(
            checks,
            student_client,
            "roadmap: detail read",
            "GET",
            f"/api/roadmaps/{roadmap_id}",
        )
        call(
            checks,
            student_client,
            "roadmap: status update",
            "PATCH",
            f"/api/roadmaps/{roadmap_id}",
            payload={"status": "paused"},
            csrf=student_csrf,
        )
        if tasks:
            task_id = tasks[0].get("id")
            task_response = call(
                checks,
                student_client,
                "roadmap: task status update",
                "PATCH",
                f"/api/roadmaps/{roadmap_id}/tasks/{task_id}",
                payload={"status": "completed"},
                csrf=student_csrf,
            )
            check(
                checks,
                "roadmap: progress advanced",
                (task_response.get("progress_percent") or 0) > 0,
            )

        regenerated = call(
            checks,
            student_client,
            "roadmap: regeneration preserves progress",
            "POST",
            "/api/roadmaps/generate",
            payload={"career_id": career_id},
            csrf=student_csrf,
        )
        check(checks, "roadmap: existing row reused", regenerated.get("created") is False)

        with app.app_context():
            roadmap_row = db.session.get(LearningRoadmap, roadmap_id)
            check(
                checks,
                "database: roadmap-profile-career relationships",
                roadmap_row is not None
                and roadmap_row.student_profile_id == profile_id
                and roadmap_row.career_id == career_id,
            )
            check(
                checks,
                "database: roadmap status update persisted",
                roadmap_row is not None and roadmap_row.status == "paused",
            )
            check(
                checks,
                "database: task rows and completion persisted",
                roadmap_row is not None
                and len(roadmap_row.tasks) > 0
                and any(task.status == "completed" for task in roadmap_row.tasks),
            )

    admin_client, admin_csrf = login(app, admin_email, privileged_password, checks, "admin")
    admin_me = call(checks, admin_client, "admin: me", "GET", "/api/auth/me")
    check(checks, "admin: role", (admin_me.get("user") or {}).get("role") == "admin")
    call(checks, admin_client, "admin: overview", "GET", "/api/admin/overview")

    # Phase 4: the active tenant comes from the signed session, never from a
    # client-supplied header or query parameter.
    call(
        checks,
        admin_client,
        "admin: select verified staging school",
        "POST",
        "/api/tenants/active",
        payload={"institution_id": institution_id},
        csrf=admin_csrf,
    )
    active_tenant = call(checks, admin_client, "admin: active tenant", "GET", "/api/tenants/active")
    check(
        checks,
        "phase4: active tenant is verified",
        (active_tenant.get("active_institution") or {}).get("verification_status") == "verified",
    )
    profile = call(checks, admin_client, "phase4: institution profile", "GET", "/api/admin/institution/profile")
    check(checks, "phase4: profile is active school", (profile.get("institution") or {}).get("id") == institution_id)
    summary = call(checks, admin_client, "phase4: institution summary", "GET", "/api/admin/institution/summary")
    check(checks, "phase4: summary reports student", (summary.get("summary") or {}).get("students", 0) >= 1)
    call(checks, admin_client, "phase4: institution members", "GET", "/api/admin/institution/members")
    call(checks, admin_client, "phase4: institution activity", "GET", "/api/admin/institution/activity")

    invitation_email = f"staging-invite-{stamp}@example.com"
    invitation_body = call(
        checks,
        admin_client,
        "phase4: create student invitation",
        "POST",
        "/api/admin/institution/invitations",
        expected=201,
        payload={"email": invitation_email, "membership_role": "counsellor"},
        csrf=admin_csrf,
    )
    invitation = invitation_body.get("invitation") or {}
    invitation_code = invitation.get("code")
    check(checks, "phase4: invitation code returned once", bool(invitation_code))
    listed_invitations = call(
        checks, admin_client, "phase4: list invitations", "GET", "/api/admin/institution/invitations"
    )
    check(
        checks,
        "phase4: invitation code not listed",
        all("code" not in item for item in listed_invitations.get("invitations") or []),
    )
    if invitation_code:
        preview = call(
            checks,
            admin_client,
            "phase4: preview invitation",
            "GET",
            f"/api/invitations/{invitation_code}",
        )
        check(checks, "phase4: invitation preview masked", "***@" in (preview.get("invitation") or {}).get("email_hint", ""))
        call(
            checks,
            admin_client,
            "phase4: revoke invitation",
            "POST",
            f"/api/admin/institution/invitations/{invitation.get('id')}/revoke",
            csrf=admin_csrf,
        )
    admin_students = call(checks, admin_client, "admin: students", "GET", "/api/admin/students")
    check(
        checks,
        "admin: sees migrated student",
        any(
            (item.get("user") or {}).get("email") == student_email
            for item in admin_students.get("students") or []
        ),
    )
    call(checks, admin_client, "admin: counsellors", "GET", "/api/admin/counsellors")

    counsellor_client, _ = login(
        app, counsellor_email, privileged_password, checks, "counsellor"
    )
    counsellor_me = call(checks, counsellor_client, "counsellor: me", "GET", "/api/auth/me")
    check(
        checks,
        "counsellor: role",
        (counsellor_me.get("user") or {}).get("role") == "counsellor",
    )
    call(checks, counsellor_client, "counsellor: overview", "GET", "/api/counsellor/overview")
    call(checks, counsellor_client, "counsellor: students", "GET", "/api/counsellor/students")

    with app.app_context():
        admin_user = User.query.filter_by(email=admin_email).first()
        counsellor_user = User.query.filter_by(email=counsellor_email).first()
        check(
            checks,
            "database: privileged relationships",
            admin_user is not None
            and counsellor_user is not None
            and counsellor_user.counsellor_profile is not None,
        )

    results["passed"] = all(item["passed"] for item in checks)
    results["check_count"] = len(checks)
    results["failures"] = [item["check"] for item in checks if not item["passed"]]
    _write_results(args.output, results)
    print(
        json.dumps(
            {
                "passed": results["passed"],
                "database": results["database"],
                "checks": results["check_count"],
                "failures": results["failures"],
                "record_path": str(args.output),
            },
            indent=2,
        )
    )
    if not results["passed"]:
        raise SystemExit(1)


def _write_results(path: Path, results: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
