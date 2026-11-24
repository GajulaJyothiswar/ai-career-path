"""phase3 rls policies

PostgreSQL-only tenant isolation: helper functions, RLS policies, FORCE RLS and
least-privilege application role. No-op on non-PostgreSQL dialects.

Revision ID: d6e5f4a3b2c1
Revises: c1f2a3b4d5e6
Create Date: 2026-11-24 16:25:00.000000
"""
from alembic import op


revision = 'd6e5f4a3b2c1'
down_revision = 'c1f2a3b4d5e6'
branch_labels = None
depends_on = None


RLS_TABLES = [
    'users',
    'institutions',
    'institution_memberships',
    'student_profiles',
    'student_skills',
    'student_interests',
    'student_strengths',
    'recommendations',
    'student_feedback',
    'skill_gap_reports',
    'learning_roadmaps',
    'roadmap_tasks',
    'guidance_notes',
    'counsellor_profiles',
    'student_counsellor_assignments',
    'activity_logs',
]

FUNCTIONS = [
    'app_find_user_by_email(text)',
    'app_current_user_id()',
    'app_current_tenant_id()',
    'app_is_authenticated()',
    'app_institution_is_active(integer)',
    'app_has_active_membership(text)',
    'app_user_is_tenant_visible(integer)',
    'app_can_access_student_profile(integer)',
    'app_can_access_roadmap(integer)',
    'app_can_access_counsellor_profile(integer)',
    'app_can_access_assignment(integer)',
    'app_can_access_activity(integer)',
]

POLICIES = {
    'users': [
        'users_select', 'users_insert', 'users_update',
    ],
    'institutions': [
        'institutions_select',
    ],
    'institution_memberships': [
        'memberships_select', 'memberships_insert_admin',
        'memberships_update_own', 'memberships_update_admin',
        'memberships_delete_admin',
    ],
    'student_profiles': [
        'student_profiles_select', 'student_profiles_insert',
        'student_profiles_update', 'student_profiles_delete',
    ],
    'student_skills': [
        'student_skills_select', 'student_skills_insert',
        'student_skills_update', 'student_skills_delete',
    ],
    'student_interests': [
        'student_interests_select', 'student_interests_insert',
        'student_interests_update', 'student_interests_delete',
    ],
    'student_strengths': [
        'student_strengths_select', 'student_strengths_insert',
        'student_strengths_update', 'student_strengths_delete',
    ],
    'recommendations': [
        'recommendations_select', 'recommendations_insert',
        'recommendations_update', 'recommendations_delete',
    ],
    'student_feedback': [
        'student_feedback_select', 'student_feedback_insert',
        'student_feedback_update', 'student_feedback_delete',
    ],
    'skill_gap_reports': [
        'skill_gap_reports_select', 'skill_gap_reports_insert',
        'skill_gap_reports_update', 'skill_gap_reports_delete',
    ],
    'learning_roadmaps': [
        'learning_roadmaps_select', 'learning_roadmaps_insert',
        'learning_roadmaps_update', 'learning_roadmaps_delete',
    ],
    'roadmap_tasks': [
        'roadmap_tasks_select', 'roadmap_tasks_insert',
        'roadmap_tasks_update', 'roadmap_tasks_delete',
    ],
    'guidance_notes': [
        'guidance_notes_select', 'guidance_notes_insert',
        'guidance_notes_update', 'guidance_notes_delete',
    ],
    'counsellor_profiles': [
        'counsellor_profiles_select', 'counsellor_profiles_insert',
        'counsellor_profiles_update', 'counsellor_profiles_delete',
    ],
    'student_counsellor_assignments': [
        'assignments_select', 'assignments_insert',
        'assignments_update', 'assignments_delete',
    ],
    'activity_logs': [
        'activity_logs_select', 'activity_logs_insert',
    ],
}


def _create_functions():
    # Returns only the global user id. It lets unauthenticated auth flows find
    # an account without granting a SELECT policy on the users table itself.
    op.execute("""
    CREATE OR REPLACE FUNCTION app_find_user_by_email(p_email text)
    RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT u.id
        FROM users u
        WHERE lower(u.email) = lower(p_email)
        LIMIT 1;
    $$;
    """)

    op.execute("""
    CREATE OR REPLACE FUNCTION app_current_user_id()
    RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT NULLIF(current_setting('app.current_user_id', true), '')::integer;
    $$;
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_current_tenant_id()
    RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT NULLIF(current_setting('app.current_tenant_id', true), '')::integer;
    $$;
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_is_authenticated()
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT COALESCE(NULLIF(current_setting('app.is_authenticated', true), '')::boolean, false);
    $$;
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_institution_is_active(p_institution_id integer)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT EXISTS (
            SELECT 1 FROM institutions i
            WHERE i.id = p_institution_id
              AND i.is_active = true
        );
    $$;
    """)
    op.execute("""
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
    """)
    op.execute("""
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
    """)
    op.execute("""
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
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_can_access_roadmap(p_roadmap_id integer)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT EXISTS (
            SELECT 1
            FROM learning_roadmaps r
            WHERE r.id = p_roadmap_id
              AND app_can_access_student_profile(r.student_profile_id)
        );
    $$;
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_can_access_counsellor_profile(p_profile_id integer)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT EXISTS (
            SELECT 1
            FROM counsellor_profiles cp
            WHERE cp.id = p_profile_id
              AND (
                cp.user_id = app_current_user_id()
                OR (
                    app_current_tenant_id() IS NOT NULL
                    AND (app_has_active_membership('institution_admin')
                         OR app_has_active_membership('counsellor'))
                    AND EXISTS (
                        SELECT 1
                        FROM institution_memberships m
                        WHERE m.user_id = cp.user_id
                          AND m.institution_id = app_current_tenant_id()
                          AND m.membership_role = 'counsellor'
                          AND m.status = 'active'
                    )
                )
              )
        );
    $$;
    """)
    op.execute("""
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
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION app_can_access_activity(p_log_id integer)
    RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = public, pg_temp
    AS $$
        SELECT EXISTS (
            SELECT 1
            FROM activity_logs l
            WHERE l.id = p_log_id
              AND (
                l.user_id = app_current_user_id()
                OR (
                    l.institution_id = app_current_tenant_id()
                    AND app_has_active_membership('institution_admin')
                )
              )
        );
    $$;
    """)


def _create_policies():
    op.execute("""
    CREATE POLICY users_select ON users FOR SELECT TO pathfinder_app
    USING (
        app_is_authenticated()
        AND (id = app_current_user_id() OR app_user_is_tenant_visible(id))
    );
    """)
    op.execute("""
    CREATE POLICY users_insert ON users FOR INSERT TO pathfinder_app
    WITH CHECK (true);
    """)
    op.execute("""
    CREATE POLICY users_update ON users FOR UPDATE TO pathfinder_app
    USING (
        app_is_authenticated()
        AND (
            id = app_current_user_id()
            OR (
                app_current_tenant_id() IS NOT NULL
                AND app_has_active_membership('institution_admin')
                AND app_user_is_tenant_visible(id)
            )
        )
    )
    WITH CHECK (
        app_is_authenticated()
        AND (
            id = app_current_user_id()
            OR (
                app_current_tenant_id() IS NOT NULL
                AND app_has_active_membership('institution_admin')
                AND app_user_is_tenant_visible(id)
            )
        )
    );
    """)

    op.execute("""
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
    """)

    op.execute("""
    CREATE POLICY memberships_select ON institution_memberships FOR SELECT TO pathfinder_app
    USING (
        app_is_authenticated()
        AND (
            user_id = app_current_user_id()
            OR (
                institution_id = app_current_tenant_id()
                AND app_has_active_membership('institution_admin')
            )
        )
    );
    """)
    op.execute("""
    CREATE POLICY memberships_insert_admin ON institution_memberships FOR INSERT TO pathfinder_app
    WITH CHECK (
        institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    );
    """)
    op.execute("""
    CREATE POLICY memberships_update_own ON institution_memberships FOR UPDATE TO pathfinder_app
    USING (user_id = app_current_user_id())
    WITH CHECK (user_id = app_current_user_id());
    """)
    op.execute("""
    CREATE POLICY memberships_update_admin ON institution_memberships FOR UPDATE TO pathfinder_app
    USING (
        institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    )
    WITH CHECK (
        institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    );
    """)
    op.execute("""
    CREATE POLICY memberships_delete_admin ON institution_memberships FOR DELETE TO pathfinder_app
    USING (
        institution_id = app_current_tenant_id()
        AND app_has_active_membership('institution_admin')
    );
    """)

    profile_tables = {
        'student_skills': 'student_profile_id',
        'student_interests': 'student_profile_id',
        'student_strengths': 'student_profile_id',
        'recommendations': 'student_profile_id',
        'student_feedback': 'student_profile_id',
        'skill_gap_reports': 'student_profile_id',
        'learning_roadmaps': 'student_profile_id',
        'guidance_notes': 'student_profile_id',
    }
    for table, column in profile_tables.items():
        predicate = f"app_can_access_student_profile({column})"
        op.execute(f"""
        CREATE POLICY {table}_select ON {table} FOR SELECT TO pathfinder_app
        USING ({predicate});
        """)
        op.execute(f"""
        CREATE POLICY {table}_insert ON {table} FOR INSERT TO pathfinder_app
        WITH CHECK ({predicate});
        """)
        op.execute(f"""
        CREATE POLICY {table}_update ON {table} FOR UPDATE TO pathfinder_app
        USING ({predicate}) WITH CHECK ({predicate});
        """)
        op.execute(f"""
        CREATE POLICY {table}_delete ON {table} FOR DELETE TO pathfinder_app
        USING ({predicate});
        """)

    op.execute("""
    CREATE POLICY student_profiles_select ON student_profiles FOR SELECT TO pathfinder_app
    USING (app_can_access_student_profile(id));
    """)
    op.execute("""
    CREATE POLICY student_profiles_insert ON student_profiles FOR INSERT TO pathfinder_app
    WITH CHECK (user_id = app_current_user_id());
    """)
    op.execute("""
    CREATE POLICY student_profiles_update ON student_profiles FOR UPDATE TO pathfinder_app
    USING (app_can_access_student_profile(id)) WITH CHECK (app_can_access_student_profile(id));
    """)
    op.execute("""
    CREATE POLICY student_profiles_delete ON student_profiles FOR DELETE TO pathfinder_app
    USING (app_can_access_student_profile(id));
    """)

    op.execute("""
    CREATE POLICY roadmap_tasks_select ON roadmap_tasks FOR SELECT TO pathfinder_app
    USING (app_can_access_roadmap(roadmap_id));
    """)
    op.execute("""
    CREATE POLICY roadmap_tasks_insert ON roadmap_tasks FOR INSERT TO pathfinder_app
    WITH CHECK (app_can_access_roadmap(roadmap_id));
    """)
    op.execute("""
    CREATE POLICY roadmap_tasks_update ON roadmap_tasks FOR UPDATE TO pathfinder_app
    USING (app_can_access_roadmap(roadmap_id)) WITH CHECK (app_can_access_roadmap(roadmap_id));
    """)
    op.execute("""
    CREATE POLICY roadmap_tasks_delete ON roadmap_tasks FOR DELETE TO pathfinder_app
    USING (app_can_access_roadmap(roadmap_id));
    """)

    op.execute("""
    CREATE POLICY counsellor_profiles_select ON counsellor_profiles FOR SELECT TO pathfinder_app
    USING (app_can_access_counsellor_profile(id));
    """)
    op.execute("""
    CREATE POLICY counsellor_profiles_insert ON counsellor_profiles FOR INSERT TO pathfinder_app
    WITH CHECK (user_id = app_current_user_id());
    """)
    op.execute("""
    CREATE POLICY counsellor_profiles_update ON counsellor_profiles FOR UPDATE TO pathfinder_app
    USING (app_can_access_counsellor_profile(id)) WITH CHECK (app_can_access_counsellor_profile(id));
    """)
    op.execute("""
    CREATE POLICY counsellor_profiles_delete ON counsellor_profiles FOR DELETE TO pathfinder_app
    USING (app_can_access_counsellor_profile(id));
    """)

    assignment_insert_check = """
        (
            EXISTS (
                SELECT 1 FROM counsellor_profiles cp
                WHERE cp.id = counsellor_profile_id
                  AND cp.user_id = app_current_user_id()
            )
            OR (
                institution_id = app_current_tenant_id()
                AND app_has_active_membership('institution_admin')
            )
        )
    """
    op.execute(f"""
    CREATE POLICY assignments_select ON student_counsellor_assignments FOR SELECT TO pathfinder_app
    USING (app_can_access_assignment(id));
    """)
    op.execute(f"""
    CREATE POLICY assignments_insert ON student_counsellor_assignments FOR INSERT TO pathfinder_app
    WITH CHECK ({assignment_insert_check});
    """)
    op.execute(f"""
    CREATE POLICY assignments_update ON student_counsellor_assignments FOR UPDATE TO pathfinder_app
    USING (app_can_access_assignment(id)) WITH CHECK (app_can_access_assignment(id));
    """)
    op.execute(f"""
    CREATE POLICY assignments_delete ON student_counsellor_assignments FOR DELETE TO pathfinder_app
    USING (app_can_access_assignment(id));
    """)

    activity_predicate = """
        (
            user_id = app_current_user_id()
            OR (
                institution_id = app_current_tenant_id()
                AND app_has_active_membership('institution_admin')
            )
        )
    """
    op.execute(f"""
    CREATE POLICY activity_logs_select ON activity_logs FOR SELECT TO pathfinder_app
    USING ({activity_predicate});
    """)
    op.execute(f"""
    CREATE POLICY activity_logs_insert ON activity_logs FOR INSERT TO pathfinder_app
    WITH CHECK ({activity_predicate});
    """)


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return

    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pathfinder_app') THEN
            CREATE ROLE pathfinder_app LOGIN;
        END IF;
    END
    $$;
    """)
    op.execute("""
    DO $$
    BEGIN
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO pathfinder_app', current_database());
    END
    $$;
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO pathfinder_app;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO pathfinder_app;")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO pathfinder_app;")

    _create_functions()
    op.execute("REVOKE ALL ON FUNCTION " + ", ".join(FUNCTIONS) + " FROM PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION " + ", ".join(FUNCTIONS) + " TO pathfinder_app;")

    _create_policies()
    for table in RLS_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return

    for table, policies in POLICIES.items():
        for policy in policies:
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table};")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    # Dropping the functions also removes their grants. IF EXISTS keeps the
    # downgrade usable when an earlier revision did not create every helper.
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function};")

    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM pathfinder_app;")
    op.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM pathfinder_app;")
    op.execute("REVOKE USAGE ON SCHEMA public FROM pathfinder_app;")
    op.execute("""
    DO $$
    BEGIN
        EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM pathfinder_app', current_database());
    END
    $$;
    """)
    op.execute("DROP ROLE IF EXISTS pathfinder_app;")
