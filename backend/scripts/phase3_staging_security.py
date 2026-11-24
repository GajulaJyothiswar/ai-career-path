"""Phase 3 PostgreSQL staging RLS and tenant-isolation harness.

Run only against ``pathfinder_staging``. Geometry is seeded through the
administrative connection; every isolation assertion executes as the dedicated
non-superuser role ``pathfinder_app``. Credentials are supplied through
environment variables and are never written to the evidence file.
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
    CounsellorProfile,
    Institution,
    InstitutionInvitation,
    InstitutionMembership,
    PrivacyRequest,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.models.base import utcnow  # noqa: E402
from app.services.auth_service import hash_secret, token_digest  # noqa: E402


RLS_TABLES = [
    "users",
    "institutions",
    "institution_memberships",
    "student_profiles",
    "recommendations",
    "learning_roadmaps",
    "guidance_notes",
    "student_counsellor_assignments",
    "activity_logs",
    "institution_invitations",
    "student_school_consents",
    "privacy_requests",
]


def record(checks: list[dict], name: str, passed: bool, detail: dict | None = None) -> None:
    entry = {"check": name, "passed": bool(passed)}
    if detail:
        entry["detail"] = detail
    checks.append(entry)


def set_context(connection, user_id: int | None, tenant_id: int | None, authenticated: bool = True) -> None:
    values = {
        "app.current_user_id": str(user_id) if user_id is not None else "",
        "app.current_tenant_id": str(tenant_id) if tenant_id is not None else "",
        "app.is_authenticated": "true" if authenticated else "false",
        "app.current_invitation_id": "",
    }
    for name, value in values.items():
        connection.execute(
            sa.text("SELECT set_config(:name, :value, true)"),
            {"name": name, "value": value},
        )


def visible_ids(connection, table: str, seeded_ids: set[int]) -> set[int]:
    rows = connection.execute(sa.text(f"SELECT id FROM {table}")).scalars().all()
    return set(rows) & seeded_ids


def transaction(app_engine, user_id: int | None, tenant_id: int | None, authenticated: bool = True):
    connection = app_engine.connect()
    connection.begin()
    set_context(connection, user_id, tenant_id, authenticated)
    return connection


def seed(database_url: str) -> dict:
    os.environ.setdefault("FLASK_ENV", "staging")
    os.environ.setdefault("DATABASE_URL", database_url)
    os.environ.setdefault("TRUSTED_HOSTS", "127.0.0.1,localhost")
    os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173")
    if not os.environ.get("SECRET_KEY"):
        raise SystemExit("Set SECRET_KEY for staging security checks.")

    app = create_app("staging")
    stamp = secrets.token_hex(4)
    password_hash = hash_secret(secrets.token_urlsafe(18))

    def user(label: str, role: str):
        record = User(
            full_name=f"Phase3 {label} {stamp}",
            email=f"phase3-{label}-{stamp}@example.com",
            role=role,
            is_email_verified=True,
            is_active=True,
            consent_data_collection=True,
            password_hash=password_hash,
        )
        if role == "student":
            record.student_profile = StudentProfile(user=record)
        if role == "counsellor":
            record.counsellor_profile = CounsellorProfile(is_active=True)
        db.session.add(record)
        db.session.flush()
        return record

    with app.app_context():
        school_a = Institution(
            name=f"Phase3 School A {stamp}",
            code=f"phase3-a-{stamp}",
            is_active=True,
        )
        school_b = Institution(
            name=f"Phase3 School B {stamp}",
            code=f"phase3-b-{stamp}",
            is_active=True,
        )
        db.session.add_all([school_a, school_b])
        db.session.flush()

        global_admin = user("global-admin", "admin")
        admin_a = user("admin-a", "admin")
        admin_b = user("admin-b", "admin")
        counsellor_a = user("counsellor-a", "counsellor")
        student_a = user("student-a", "student")
        unassigned_a = user("unassigned-a", "student")
        no_consent_a = user("no-consent-a", "student")
        student_b = user("student-b", "student")

        def membership(member, institution, role):
            db.session.add(
                InstitutionMembership(
                    user_id=member.id,
                    institution_id=institution.id,
                    membership_role=role,
                    status="active",
                )
            )

        def consent(member, institution, counsellor_access=False):
            db.session.add(
                StudentSchoolConsent(
                    user_id=member.id,
                    institution_id=institution.id,
                    school_participation=True,
                    data_sharing=True,
                    counsellor_access=counsellor_access,
                    guardian_required=False,
                    guardian_consent=False,
                    granted_at=utcnow(),
                )
            )

        membership(admin_a, school_a, "institution_admin")
        membership(admin_b, school_b, "institution_admin")
        membership(counsellor_a, school_a, "counsellor")
        membership(student_a, school_a, "student")
        membership(unassigned_a, school_a, "student")
        membership(no_consent_a, school_a, "student")
        membership(student_b, school_b, "student")
        consent(student_a, school_a, counsellor_access=True)
        consent(unassigned_a, school_a)
        consent(student_b, school_b)
        db.session.flush()

        db.session.add(
            StudentCounsellorAssignment(
                student_profile_id=student_a.student_profile.id,
                counsellor_profile_id=counsellor_a.counsellor_profile.id,
                assigned_by_user_id=admin_a.id,
                institution_id=school_a.id,
                is_active=True,
            )
        )
        db.session.commit()

        return {
            "stamp": stamp,
            "school_a_id": school_a.id,
            "school_b_id": school_b.id,
            "global_admin_id": global_admin.id,
            "admin_a_id": admin_a.id,
            "admin_b_id": admin_b.id,
            "counsellor_a_id": counsellor_a.id,
            "student_a_id": student_a.id,
            "student_a_profile_id": student_a.student_profile.id,
            "unassigned_a_id": unassigned_a.id,
            "unassigned_a_profile_id": unassigned_a.student_profile.id,
            "no_consent_a_id": no_consent_a.id,
            "no_consent_a_profile_id": no_consent_a.student_profile.id,
            "student_b_id": student_b.id,
            "student_b_profile_id": student_b.student_profile.id,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    admin_url = os.environ.get("DATABASE_URL", "")
    if not admin_url.startswith("postgresql+psycopg://"):
        raise SystemExit("Phase 3 security checks require a PostgreSQL DATABASE_URL.")
    admin_engine = sa.engine.make_url(admin_url)
    if admin_engine.database != "pathfinder_staging":
        raise SystemExit(
            f"Refusing to run Phase 3 checks against database '{admin_engine.database}'."
        )

    checks: list[dict] = []
    evidence = seed(admin_url)
    seeded_user_ids = {
        evidence["global_admin_id"],
        evidence["admin_a_id"],
        evidence["admin_b_id"],
        evidence["counsellor_a_id"],
        evidence["student_a_id"],
        evidence["unassigned_a_id"],
        evidence["no_consent_a_id"],
        evidence["student_b_id"],
    }
    seeded_profile_ids = {
        evidence["student_a_profile_id"],
        evidence["unassigned_a_profile_id"],
        evidence["no_consent_a_profile_id"],
        evidence["student_b_profile_id"],
    }

    admin_engine = sa.create_engine(admin_url, future=True)
    app_url = admin_url.replace("://postgres@", "://pathfinder_app@")
    app_engine = sa.create_engine(app_url, future=True)

    with app_engine.connect() as connection:
        role = connection.execute(
            sa.text(
                "SELECT current_user, rolsuper, rolbypassrls "
                "FROM pg_roles WHERE rolname = current_user"
            )
        ).one()
        record(
            checks,
            "application role is non-superuser without BYPASSRLS",
            role[0] == "pathfinder_app" and not role[1] and not role[2],
            {"role": role[0], "superuser": role[1], "bypassrls": role[2]},
        )
        for table in RLS_TABLES:
            flags = connection.execute(
                sa.text(
                    "SELECT relrowsecurity, relforcerowsecurity "
                    "FROM pg_class WHERE oid = to_regclass(:name)::oid"
                ),
                {"name": f"public.{table}"},
            ).one()
            record(
                checks,
                f"RLS and FORCE enabled on {table}",
                bool(flags[0]) and bool(flags[1]),
                {"rls": bool(flags[0]), "force": bool(flags[1])},
            )

    # Global admin without membership: no automatic access to student data.
    connection = transaction(app_engine, evidence["global_admin_id"], evidence["school_a_id"])
    record(
        checks,
        "global admin without membership sees only self",
        visible_ids(connection, "users", seeded_user_ids) == {evidence["global_admin_id"]},
    )
    record(
        checks,
        "global admin without membership sees no student profiles",
        visible_ids(connection, "student_profiles", seeded_profile_ids) == set(),
    )
    connection.rollback()
    connection.close()

    # Institution admin A: same-school access only.
    connection = transaction(app_engine, evidence["admin_a_id"], evidence["school_a_id"])
    record(
        checks,
        "institution admin sees same-school users",
        visible_ids(connection, "users", seeded_user_ids)
        == {
            evidence["admin_a_id"],
            evidence["counsellor_a_id"],
            evidence["student_a_id"],
            evidence["unassigned_a_id"],
        },
    )
    record(
        checks,
        "institution admin cannot see cross-school users",
        evidence["student_b_id"] not in visible_ids(connection, "users", seeded_user_ids)
        and evidence["admin_b_id"] not in visible_ids(connection, "users", seeded_user_ids),
    )
    record(
        checks,
        "institution admin sees same-school student profiles",
        visible_ids(connection, "student_profiles", seeded_profile_ids)
        == {evidence["student_a_profile_id"], evidence["unassigned_a_profile_id"]},
    )
    record(
        checks,
        "student without school consent is hidden from institution admin",
        evidence["no_consent_a_profile_id"]
        not in visible_ids(connection, "student_profiles", seeded_profile_ids)
        and evidence["no_consent_a_id"] not in visible_ids(connection, "users", seeded_user_ids),
    )

    forged_users = visible_ids(connection, "users", seeded_user_ids)
    forged_profiles = visible_ids(connection, "student_profiles", seeded_profile_ids)
    set_context(connection, evidence["admin_a_id"], evidence["school_b_id"])
    record(
        checks,
        "forged tenant context does not grant cross-school reads",
        visible_ids(connection, "users", seeded_user_ids) == {evidence["admin_a_id"]}
        and visible_ids(connection, "student_profiles", seeded_profile_ids) == set(),
        {"before_users": len(forged_users), "before_profiles": len(forged_profiles)},
    )
    connection.rollback()
    connection.close()

    # Counsellor A: assigned student only, including within the same school.
    connection = transaction(app_engine, evidence["counsellor_a_id"], evidence["school_a_id"])
    record(
        checks,
        "assigned counsellor sees only assigned student profile",
        visible_ids(connection, "student_profiles", seeded_profile_ids)
        == {evidence["student_a_profile_id"]},
    )
    record(
        checks,
        "counsellor cannot see unassigned same-school student user",
        evidence["unassigned_a_id"] not in visible_ids(connection, "users", seeded_user_ids),
    )
    connection.rollback()
    connection.close()

    # Direct cross-tenant writes are filtered to zero rows.
    connection = transaction(app_engine, evidence["admin_a_id"], evidence["school_a_id"])
    update = connection.execute(
        sa.text("UPDATE student_profiles SET state = 'Hacked' WHERE id = :id"),
        {"id": evidence["student_b_profile_id"]},
    )
    delete_profile = connection.execute(
        sa.text("DELETE FROM student_profiles WHERE id = :id"),
        {"id": evidence["student_b_profile_id"]},
    )
    delete_user = connection.execute(
        sa.text("DELETE FROM users WHERE id = :id"),
        {"id": evidence["student_b_id"]},
    )
    record(
        checks,
        "cross-tenant direct UPDATE/DELETE affect zero rows",
        update.rowcount == 0 and delete_profile.rowcount == 0 and delete_user.rowcount == 0,
        {
            "update_rowcount": update.rowcount,
            "delete_profile_rowcount": delete_profile.rowcount,
            "delete_user_rowcount": delete_user.rowcount,
        },
    )
    own_update = connection.execute(
        sa.text("UPDATE student_profiles SET state = 'RLS Verified' WHERE id = :id"),
        {"id": evidence["student_a_profile_id"]},
    )
    record(
        checks,
        "same-tenant direct UPDATE succeeds",
        own_update.rowcount == 1,
        {"rowcount": own_update.rowcount},
    )
    connection.rollback()
    connection.close()

    # row_security = off must not allow a non-superuser to bypass policies.
    connection = app_engine.connect()
    connection.begin()
    set_context(connection, evidence["admin_a_id"], evidence["school_a_id"])
    connection.execute(sa.text("SET LOCAL row_security = off"))
    bypass_blocked = False
    detail = {}
    try:
        connection.execute(sa.text("SELECT id FROM users")).all()
    except sa.exc.DBAPIError as error:
        bypass_blocked = "row-level security" in str(error).lower() or "row_security" in str(error).lower()
        detail = {"error_type": type(error.orig).__name__ if error.orig else None}
    record(checks, "row_security = off bypass attempt is blocked", bypass_blocked, detail)
    connection.rollback()
    connection.close()

    # Consent is part of the database policy, not only the application layer.
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text("UPDATE users SET consent_data_collection = false WHERE id = :id"),
            {"id": evidence["student_a_id"]},
        )
    connection = transaction(app_engine, evidence["admin_a_id"], evidence["school_a_id"])
    record(
        checks,
        "student profile hidden after consent is withdrawn",
        evidence["student_a_profile_id"]
        not in visible_ids(connection, "student_profiles", seeded_profile_ids),
    )
    connection.rollback()
    connection.close()
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text("UPDATE users SET consent_data_collection = true WHERE id = :id"),
            {"id": evidence["student_a_id"]},
        )

    # Transfer revokes former-school read access while preserving student data.
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "UPDATE institution_memberships SET status = 'inactive', deactivated_at = now() "
                "WHERE user_id = :student_id AND institution_id = :school_a"
            ),
            {"student_id": evidence["student_a_id"], "school_a": evidence["school_a_id"]},
        )
        connection.execute(
            sa.text(
                "INSERT INTO institution_memberships "
                "(user_id, institution_id, membership_role, status, created_at, updated_at) "
                "VALUES (:student_id, :school_b, 'student', 'active', now(), now())"
            ),
            {"student_id": evidence["student_a_id"], "school_b": evidence["school_b_id"]},
        )
        connection.execute(
            sa.text(
                "INSERT INTO student_school_consents "
                "(user_id, institution_id, school_participation, data_sharing, "
                "counsellor_access, guardian_required, guardian_consent, granted_at, "
                "created_at, updated_at) "
                "VALUES (:student_id, :school_b, true, true, true, false, false, now(), now(), now())"
            ),
            {"student_id": evidence["student_a_id"], "school_b": evidence["school_b_id"]},
        )
        connection.execute(
            sa.text(
                "UPDATE student_counsellor_assignments SET is_active = false "
                "WHERE student_profile_id = :profile_id"
            ),
            {"profile_id": evidence["student_a_profile_id"]},
        )
        connection.execute(
            sa.text("UPDATE users SET session_version = session_version + 1 WHERE id = :id"),
            {"id": evidence["student_a_id"]},
        )

    connection = transaction(app_engine, evidence["admin_a_id"], evidence["school_a_id"])
    record(
        checks,
        "former school loses student access after transfer",
        evidence["student_a_profile_id"]
        not in visible_ids(connection, "student_profiles", seeded_profile_ids),
    )
    connection.rollback()
    connection.close()

    connection = transaction(app_engine, evidence["admin_b_id"], evidence["school_b_id"])
    record(
        checks,
        "new school gains student access after transfer",
        evidence["student_a_profile_id"]
        in visible_ids(connection, "student_profiles", seeded_profile_ids),
    )
    connection.rollback()
    connection.close()

    # Phase 4: verification status and consent are enforced by RLS helpers.
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "UPDATE institutions SET verification_status = 'pending' WHERE id = :id"
            ),
            {"id": evidence["school_b_id"]},
        )
    connection = transaction(app_engine, evidence["admin_b_id"], evidence["school_b_id"])
    record(
        checks,
        "unverified institution grants no student access",
        visible_ids(connection, "student_profiles", seeded_profile_ids) == set(),
    )
    connection.rollback()
    connection.close()
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "UPDATE institutions SET verification_status = 'verified' WHERE id = :id"
            ),
            {"id": evidence["school_b_id"]},
        )

    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "UPDATE student_school_consents SET withdrawn_at = now() "
                "WHERE user_id = :student_id AND institution_id = :institution_id"
            ),
            {
                "student_id": evidence["student_a_id"],
                "institution_id": evidence["school_b_id"],
            },
        )
    connection = transaction(app_engine, evidence["admin_b_id"], evidence["school_b_id"])
    record(
        checks,
        "withdrawn school consent hides student from new school",
        evidence["student_a_profile_id"]
        not in visible_ids(connection, "student_profiles", seeded_profile_ids),
    )
    connection.rollback()
    connection.close()
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "UPDATE student_school_consents SET withdrawn_at = NULL "
                "WHERE user_id = :student_id AND institution_id = :institution_id"
            ),
            {
                "student_id": evidence["student_a_id"],
                "institution_id": evidence["school_b_id"],
            },
        )

    invitation_code = f"PF-S-{evidence['stamp']}"
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO institution_invitations "
                "(institution_id, email, membership_role, code_hash, expires_at, "
                "created_at, updated_at) "
                "VALUES (:institution_id, :email, 'student', :code_hash, now() + interval '1 hour', "
                "now(), now())"
            ),
            {
                "institution_id": evidence["school_a_id"],
                "email": f"phase4-invite-{evidence['stamp']}@example.com",
                "code_hash": token_digest(invitation_code),
            },
        )
    connection = transaction(app_engine, evidence["student_a_id"], evidence["school_a_id"])
    invitation_row = connection.execute(
        sa.text("SELECT invitation_id, institution_id FROM app_invitation_context(:code)"),
        {"code": invitation_code},
    ).first()
    record(
        checks,
        "invitation helper resolves a valid unused code",
        invitation_row is not None and invitation_row[1] == evidence["school_a_id"],
    )
    record(
        checks,
        "invitation is invisible until bound to the request",
        visible_ids(connection, "institution_invitations", {invitation_row[0]}) == set()
        if invitation_row
        else False,
    )
    if invitation_row:
        connection.execute(
            sa.text("SELECT set_config('app.current_invitation_id', :value, true)"),
            {"value": str(invitation_row[0])},
        )
        record(
            checks,
            "bound invitation is visible to its invitee",
            visible_ids(connection, "institution_invitations", {invitation_row[0]})
            == {invitation_row[0]},
        )
    connection.rollback()
    connection.close()

    # A deactivated institution cannot be used as an active tenant.
    with admin_engine.begin() as connection:
        connection.execute(
            sa.text("UPDATE institutions SET is_active = false WHERE id = :id"),
            {"id": evidence["school_b_id"]},
        )
    connection = transaction(app_engine, evidence["admin_b_id"], evidence["school_b_id"])
    record(
        checks,
        "deactivated institution grants no student access",
        visible_ids(connection, "student_profiles", seeded_profile_ids) == set(),
    )
    connection.rollback()
    connection.close()

    results = {
        "ran_at_utc": datetime.now(timezone.utc).isoformat(),
        "database": "pathfinder_staging",
        "application_role": "pathfinder_app",
        "checks": checks,
        "passed": sum(1 for item in checks if item["passed"]),
        "failed": sum(1 for item in checks if not item["passed"]),
        "seed": evidence,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({"passed": results["passed"], "failed": results["failed"], "output": str(args.output)}))
    if results["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
