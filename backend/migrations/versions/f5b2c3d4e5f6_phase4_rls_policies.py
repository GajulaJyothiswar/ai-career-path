"""phase4 onboarding rls policies

Extends the Phase 3 tenant boundary with verified institutions, school consent,
invitation-bound onboarding and privacy-request policies. PostgreSQL only;
no-op on other dialects.

Revision ID: f5b2c3d4e5f6
Revises: e4a1b2c3d4e5
Create Date: 2026-11-24 17:15:00.000000
"""
from alembic import op


revision = 'f5b2c3d4e5f6'
down_revision = 'e4a1b2c3d4e5'
branch_labels = None
depends_on = None


NEW_TABLES = [
    'institution_invitations',
    'student_school_consents',
    'privacy_requests',
]

NEW_FUNCTIONS = [
    'app_current_invitation_id()',
    'app_current_invitation_institution_id()',
    'app_current_invitation_role()',
    'app_current_invitation_matches(text)',
    'app_invitation_context(text)',
    'app_is_platform_admin()',
    'app_institution_is_verified(integer)',
    'app_student_has_school_consent(integer,integer,text)',
]

REPLACED_FUNCTIONS = [
    'app_has_active_membership(text)',
    'app_user_is_tenant_visible(integer)',
    'app_can_access_student_profile(integer)',
    'app_can_access_assignment(integer)',
]

ALL_FUNCTIONS = NEW_FUNCTIONS + REPLACED_FUNCTIONS

NEW_POLICIES = {
    'institutions': [
        'institutions_select', 'institutions_insert_admin', 'institutions_update_admin',
    ],
    'institution_memberships': [
        'memberships_insert_invitation', 'memberships_insert_platform_admin',
    ],
    'institution_invitations': [
        'invitations_select', 'invitations_insert', 'invitations_update', 'invitations_delete',
    ],
    'student_school_consents': [
        'school_consents_select', 'school_consents_insert', 'school_consents_update',
    ],
    'privacy_requests': [
        'privacy_requests_select', 'privacy_requests_insert', 'privacy_requests_update',
    ],
}


PHASE4_FUNCTIONS = {
'app_current_invitation_id': """
CREATE OR REPLACE FUNCTION app_current_invitation_id()
RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT NULLIF(current_setting('app.current_invitation_id', true), '')::integer;
$$;
""",
'app_current_invitation_institution_id': """
CREATE OR REPLACE FUNCTION app_current_invitation_institution_id()
RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT i.institution_id
    FROM institution_invitations i
    WHERE i.id = app_current_invitation_id()
    LIMIT 1;
$$;
""",
'app_current_invitation_role': """
CREATE OR REPLACE FUNCTION app_current_invitation_role()
RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT i.membership_role
    FROM institution_invitations i
    WHERE i.id = app_current_invitation_id()
    LIMIT 1;
$$;
""",
'app_current_invitation_matches': """
CREATE OR REPLACE FUNCTION app_current_invitation_matches(p_role text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM institution_invitations i
        JOIN users u ON lower(u.email) = lower(i.email)
        WHERE i.id = app_current_invitation_id()
          AND u.id = app_current_user_id()
          AND i.membership_role = p_role
          AND i.consumed_at IS NULL
          AND i.revoked_at IS NULL
          AND i.expires_at > now()
          AND app_institution_is_verified(i.institution_id)
    );
$$;
""",
'app_invitation_context': """
CREATE OR REPLACE FUNCTION app_invitation_context(p_code text)
RETURNS TABLE(invitation_id integer, institution_id integer)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT i.id, i.institution_id
    FROM institution_invitations i
    JOIN institutions inst ON inst.id = i.institution_id
    WHERE i.code_hash = encode(sha256(convert_to(p_code, 'UTF8')), 'hex')
      AND i.consumed_at IS NULL
      AND i.revoked_at IS NULL
      AND i.expires_at > now()
      AND inst.is_active = true
      AND inst.verification_status = 'verified'
    LIMIT 1;
$$;
""",
'app_institution_is_verified': """
CREATE OR REPLACE FUNCTION app_institution_is_verified(p_institution_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1 FROM institutions i
        WHERE i.id = p_institution_id
          AND i.is_active = true
          AND i.verification_status = 'verified'
    );
$$;
""",
'app_is_platform_admin': """
CREATE OR REPLACE FUNCTION app_is_platform_admin()
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1 FROM users u
        WHERE u.id = app_current_user_id()
          AND u.role = 'admin'
          AND u.is_active = true
          AND app_is_authenticated()
    );
$$;
""",
'app_student_has_school_consent': """
CREATE OR REPLACE FUNCTION app_student_has_school_consent(
    p_user_id integer,
    p_institution_id integer,
    p_purpose text DEFAULT 'school'
)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM student_school_consents c
        JOIN users student_user ON student_user.id = c.user_id
        JOIN institutions inst ON inst.id = c.institution_id
        WHERE c.user_id = p_user_id
          AND c.institution_id = p_institution_id
          AND c.withdrawn_at IS NULL
          AND c.school_participation = true
          AND c.data_sharing = true
          AND (c.guardian_required = false OR c.guardian_consent = true)
          AND (COALESCE(p_purpose, 'school') <> 'counsellor' OR c.counsellor_access = true)
          AND student_user.is_active = true
          AND student_user.consent_data_collection = true
          AND inst.is_active = true
          AND inst.verification_status = 'verified'
    );
$$;
""",
'app_has_active_membership': """
CREATE OR REPLACE FUNCTION app_has_active_membership(p_role text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM institution_memberships m
        JOIN institutions i ON i.id = m.institution_id
        JOIN users u ON u.id = m.user_id
        WHERE m.user_id = app_current_user_id()
          AND m.institution_id = app_current_tenant_id()
          AND m.membership_role = p_role
          AND m.status = 'active'
          AND i.is_active = true
          AND i.verification_status = 'verified'
          AND u.is_active = true
    );
$$;
""",
'app_user_is_tenant_visible': """
CREATE OR REPLACE FUNCTION app_user_is_tenant_visible(p_user_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT app_is_authenticated()
      AND app_current_tenant_id() IS NOT NULL
      AND (
          (
              app_has_active_membership('institution_admin')
              AND EXISTS (
                  SELECT 1
                  FROM institution_memberships target
                  WHERE target.user_id = p_user_id
                    AND target.institution_id = app_current_tenant_id()
                    AND target.status = 'active'
                    AND (
                        target.membership_role <> 'student'
                        OR app_student_has_school_consent(
                            p_user_id, app_current_tenant_id(), 'school'
                        )
                    )
              )
          )
          OR (
              app_has_active_membership('counsellor')
              AND EXISTS (
                  SELECT 1
                  FROM student_counsellor_assignments a
                  JOIN counsellor_profiles cp ON cp.id = a.counsellor_profile_id
                  JOIN student_profiles sp ON sp.id = a.student_profile_id
                  WHERE cp.user_id = app_current_user_id()
                    AND sp.user_id = p_user_id
                    AND a.institution_id = app_current_tenant_id()
                    AND a.is_active = true
                    AND app_student_has_school_consent(
                        p_user_id, app_current_tenant_id(), 'counsellor'
                    )
              )
          )
      );
$$;
""",
'app_can_access_student_profile': """
CREATE OR REPLACE FUNCTION app_can_access_student_profile(p_profile_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM student_profiles sp
        WHERE sp.id = p_profile_id
          AND (
              sp.user_id = app_current_user_id()
              OR (
                  app_current_tenant_id() IS NOT NULL
                  AND EXISTS (
                      SELECT 1
                      FROM users student_user
                      WHERE student_user.id = sp.user_id
                        AND student_user.consent_data_collection = true
                  )
                  AND (
                      (
                          app_has_active_membership('institution_admin')
                          AND EXISTS (
                              SELECT 1
                              FROM institution_memberships sm
                              WHERE sm.user_id = sp.user_id
                                AND sm.institution_id = app_current_tenant_id()
                                AND sm.membership_role = 'student'
                                AND sm.status = 'active'
                          )
                          AND app_student_has_school_consent(
                              sp.user_id, app_current_tenant_id(), 'school'
                          )
                      )
                      OR (
                          app_has_active_membership('counsellor')
                          AND EXISTS (
                              SELECT 1
                              FROM student_counsellor_assignments a
                              JOIN counsellor_profiles cp ON cp.id = a.counsellor_profile_id
                              WHERE a.student_profile_id = sp.id
                                AND cp.user_id = app_current_user_id()
                                AND a.institution_id = app_current_tenant_id()
                                AND a.is_active = true
                          )
                          AND app_student_has_school_consent(
                              sp.user_id, app_current_tenant_id(), 'counsellor'
                          )
                      )
                  )
              )
          )
    );
$$;
""",
'app_can_access_assignment': """
CREATE OR REPLACE FUNCTION app_can_access_assignment(p_assignment_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM student_counsellor_assignments a
        WHERE a.id = p_assignment_id
          AND (
              app_can_access_student_profile(a.student_profile_id)
              OR EXISTS (
                  SELECT 1
                  FROM counsellor_profiles cp
                  WHERE cp.id = a.counsellor_profile_id
                    AND cp.user_id = app_current_user_id()
              )
              OR (
                  a.institution_id = app_current_tenant_id()
                  AND app_has_active_membership('institution_admin')
                  AND app_student_has_school_consent(
                      (SELECT sp.user_id FROM student_profiles sp WHERE sp.id = a.student_profile_id),
                      a.institution_id,
                      'school'
                  )
              )
          )
    );
$$;
""",
}

PHASE4_FUNCTION_ORDER = [
    'app_current_invitation_id',
    'app_current_invitation_institution_id',
    'app_current_invitation_role',
    'app_institution_is_verified',
    'app_is_platform_admin',
    'app_current_invitation_matches',
    'app_invitation_context',
    'app_student_has_school_consent',
    'app_has_active_membership',
    'app_user_is_tenant_visible',
    'app_can_access_student_profile',
    'app_can_access_assignment',
]


PHASE3_FUNCTIONS = {
'app_has_active_membership': """
CREATE OR REPLACE FUNCTION app_has_active_membership(p_role text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM institution_memberships m
        JOIN institutions i ON i.id = m.institution_id
        JOIN users u ON u.id = m.user_id
        WHERE m.user_id = app_current_user_id()
          AND m.institution_id = app_current_tenant_id()
          AND m.membership_role = p_role
          AND m.status = 'active'
          AND i.is_active = true
          AND u.is_active = true
    );
$$;
""",
'app_user_is_tenant_visible': """
CREATE OR REPLACE FUNCTION app_user_is_tenant_visible(p_user_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT app_is_authenticated()
      AND app_current_tenant_id() IS NOT NULL
      AND (
          app_has_active_membership('institution_admin')
          OR (
              app_has_active_membership('counsellor')
              AND EXISTS (
                  SELECT 1
                  FROM student_counsellor_assignments a
                  JOIN counsellor_profiles cp ON cp.id = a.counsellor_profile_id
                  JOIN student_profiles sp ON sp.id = a.student_profile_id
                  WHERE cp.user_id = app_current_user_id()
                    AND sp.user_id = p_user_id
                    AND a.institution_id = app_current_tenant_id()
                    AND a.is_active = true
              )
          )
      )
      AND EXISTS (
          SELECT 1
          FROM institution_memberships target
          WHERE target.user_id = p_user_id
            AND target.institution_id = app_current_tenant_id()
            AND target.status = 'active'
      );
$$;
""",
'app_can_access_student_profile': """
CREATE OR REPLACE FUNCTION app_can_access_student_profile(p_profile_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM student_profiles sp
        WHERE sp.id = p_profile_id
          AND (
              sp.user_id = app_current_user_id()
              OR (
                  app_current_tenant_id() IS NOT NULL
                  AND EXISTS (
                      SELECT 1
                      FROM users student_user
                      WHERE student_user.id = sp.user_id
                        AND student_user.consent_data_collection = true
                  )
                  AND (
                      (
                          app_has_active_membership('institution_admin')
                          AND EXISTS (
                              SELECT 1
                              FROM institution_memberships sm
                              WHERE sm.user_id = sp.user_id
                                AND sm.institution_id = app_current_tenant_id()
                                AND sm.membership_role = 'student'
                                AND sm.status = 'active'
                          )
                      )
                      OR (
                          app_has_active_membership('counsellor')
                          AND EXISTS (
                              SELECT 1
                              FROM student_counsellor_assignments a
                              JOIN counsellor_profiles cp ON cp.id = a.counsellor_profile_id
                              WHERE a.student_profile_id = sp.id
                                AND cp.user_id = app_current_user_id()
                                AND a.institution_id = app_current_tenant_id()
                                AND a.is_active = true
                          )
                      )
                  )
              )
          )
    );
$$;
""",
'app_can_access_assignment': """
CREATE OR REPLACE FUNCTION app_can_access_assignment(p_assignment_id integer)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM student_counsellor_assignments a
        WHERE a.id = p_assignment_id
          AND (
              app_can_access_student_profile(a.student_profile_id)
              OR EXISTS (
                  SELECT 1
                  FROM counsellor_profiles cp
                  WHERE cp.id = a.counsellor_profile_id
                    AND cp.user_id = app_current_user_id()
              )
              OR (
                  a.institution_id = app_current_tenant_id()
                  AND app_has_active_membership('institution_admin')
              )
          )
    );
$$;
""",
}


INSTITUTIONS_ADMIN_POLICIES = """
CREATE POLICY institutions_insert_admin ON institutions FOR INSERT TO pathfinder_app
WITH CHECK (app_is_platform_admin() AND verification_status = 'pending');
CREATE POLICY institutions_update_admin ON institutions FOR UPDATE TO pathfinder_app
USING (app_is_platform_admin()) WITH CHECK (app_is_platform_admin());
"""

PHASE4_INSTITUTIONS_SELECT = """
CREATE POLICY institutions_select ON institutions FOR SELECT TO pathfinder_app
USING (
    app_is_authenticated()
    AND (
        app_is_platform_admin()
        OR (
            app_institution_is_verified(id)
            AND (
                id = app_current_tenant_id()
                OR EXISTS (
                    SELECT 1 FROM institution_memberships m
                    WHERE m.institution_id = institutions.id
                      AND m.user_id = app_current_user_id()
                      AND m.status = 'active'
                )
            )
        )
    )
);
"""

PHASE3_INSTITUTIONS_SELECT = """
CREATE POLICY institutions_select ON institutions FOR SELECT TO pathfinder_app
USING (
    app_is_authenticated()
    AND app_institution_is_active(id)
    AND (
        id = app_current_tenant_id()
        OR EXISTS (
            SELECT 1 FROM institution_memberships m
            WHERE m.institution_id = institutions.id
              AND m.user_id = app_current_user_id()
              AND m.status = 'active'
        )
    )
);
"""

MEMBERSHIPS_INVITATION_POLICY = """
CREATE POLICY memberships_insert_invitation ON institution_memberships FOR INSERT TO pathfinder_app
WITH CHECK (
    user_id = app_current_user_id()
    AND institution_id = app_current_invitation_institution_id()
    AND app_current_invitation_matches(membership_role)
);
CREATE POLICY memberships_insert_platform_admin ON institution_memberships FOR INSERT TO pathfinder_app
WITH CHECK (app_is_platform_admin() AND membership_role = 'institution_admin');
"""


def _create_phase4_policies():
    op.execute(PHASE4_INSTITUTIONS_SELECT)
    op.execute(INSTITUTIONS_ADMIN_POLICIES)
    op.execute(MEMBERSHIPS_INVITATION_POLICY)

    op.execute("""
    CREATE POLICY invitations_select ON institution_invitations FOR SELECT TO pathfinder_app
    USING (
        id = app_current_invitation_id()
        OR (
            app_is_authenticated()
            AND institution_id = app_current_tenant_id()
            AND app_has_active_membership('institution_admin')
        )
    );
    """)
    op.execute("""
    CREATE POLICY invitations_insert ON institution_invitations FOR INSERT TO pathfinder_app
    WITH CHECK (
        institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    );
    """)
    op.execute("""
    CREATE POLICY invitations_update ON institution_invitations FOR UPDATE TO pathfinder_app
    USING (
        (
            id = app_current_invitation_id()
            AND app_current_invitation_matches(membership_role)
        )
        OR (
            app_is_authenticated()
            AND institution_id = app_current_tenant_id()
            AND app_has_active_membership('institution_admin')
        )
    )
    WITH CHECK (
        (
            id = app_current_invitation_id()
            AND app_current_invitation_matches(membership_role)
        )
        OR (
            app_is_authenticated()
            AND institution_id = app_current_tenant_id()
            AND app_has_active_membership('institution_admin')
        )
    );
    """)
    op.execute("""
    CREATE POLICY invitations_delete ON institution_invitations FOR DELETE TO pathfinder_app
    USING (
        app_is_authenticated()
        AND institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    );
    """)

    own_student_membership = """
        user_id = app_current_user_id()
        AND app_institution_is_verified(institution_id)
        AND EXISTS (
            SELECT 1 FROM institution_memberships m
            WHERE m.user_id = app_current_user_id()
              AND m.institution_id = institution_id
              AND m.membership_role = 'student'
              AND m.status = 'active'
        )
    """
    op.execute(f"""
    CREATE POLICY school_consents_select ON student_school_consents FOR SELECT TO pathfinder_app
    USING (
        user_id = app_current_user_id()
        OR (
            app_is_authenticated()
            AND institution_id = app_current_tenant_id()
            AND app_has_active_membership('institution_admin')
        )
    );
    """)
    op.execute(f"""
    CREATE POLICY school_consents_insert ON student_school_consents FOR INSERT TO pathfinder_app
    WITH CHECK ({own_student_membership});
    """)
    op.execute(f"""
    CREATE POLICY school_consents_update ON student_school_consents FOR UPDATE TO pathfinder_app
    USING ({own_student_membership})
    WITH CHECK ({own_student_membership});
    """)

    privacy_admin = """
        app_is_authenticated()
        AND institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
        AND app_student_has_school_consent(user_id, institution_id, 'school')
    """
    op.execute(f"""
    CREATE POLICY privacy_requests_select ON privacy_requests FOR SELECT TO pathfinder_app
    USING (user_id = app_current_user_id() OR ({privacy_admin}));
    """)
    op.execute("""
    CREATE POLICY privacy_requests_insert ON privacy_requests FOR INSERT TO pathfinder_app
    WITH CHECK (
        user_id = app_current_user_id()
        AND (
            institution_id IS NULL
            OR (
                app_institution_is_verified(institution_id)
                AND EXISTS (
                    SELECT 1 FROM institution_memberships m
                    WHERE m.user_id = app_current_user_id()
                      AND m.institution_id = institution_id
                      AND m.membership_role = 'student'
                      AND m.status = 'active'
                )
            )
        )
    );
    """)
    op.execute(f"""
    CREATE POLICY privacy_requests_update ON privacy_requests FOR UPDATE TO pathfinder_app
    USING ({privacy_admin})
    WITH CHECK ({privacy_admin});
    """)


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return

    for name in PHASE4_FUNCTION_ORDER:
        op.execute(PHASE4_FUNCTIONS[name])
    op.execute("REVOKE ALL ON FUNCTION " + ", ".join(ALL_FUNCTIONS) + " FROM PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION " + ", ".join(ALL_FUNCTIONS) + " TO pathfinder_app;")
    # Institutions and memberships were granted in Phase 3; re-assert them so a
    # database that ran an older downgrade remains usable at the new head.
    for table in ('institutions', 'institution_memberships'):
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pathfinder_app;")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO pathfinder_app;")

    op.execute("DROP POLICY IF EXISTS institutions_select ON institutions;")
    _create_phase4_policies()

    for table in NEW_TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO pathfinder_app;")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return

    for table, policies in NEW_POLICIES.items():
        for policy in policies:
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table};")

    # Only Phase 4 tables lose their grants here. Existing Phase 3 tables must
    # keep the grants installed by d6e5f4a3b2c1.
    for table in NEW_TABLES:
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")
        op.execute(f"REVOKE ALL ON {table} FROM pathfinder_app;")

    op.execute("DROP POLICY IF EXISTS memberships_insert_invitation ON institution_memberships;")
    op.execute("DROP POLICY IF EXISTS memberships_insert_platform_admin ON institution_memberships;")
    for policy in ('institutions_insert_admin', 'institutions_update_admin', 'institutions_select'):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON institutions;")
    op.execute(PHASE3_INSTITUTIONS_SELECT)

    for function in NEW_FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function};")
    for sql in PHASE3_FUNCTIONS.values():
        op.execute(sql)
