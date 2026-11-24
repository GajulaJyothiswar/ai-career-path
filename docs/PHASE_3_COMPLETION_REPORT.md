# Phase 3 Completion Report — Multi-Tenant Isolation

**Branch:** `phase/3-multi-tenant-isolation`  
**Base commit:** `3b29ed3`  
**Database used for validation:** PostgreSQL `pathfinder_staging` only  
**Status:** Phase 3 implemented and verified on staging; Linux runtime verification remains pending.

## 1. Scope

Phase 3 adds school tenancy without removing individual-student registration,
login or account portability. A global user identity may hold multiple
institution memberships; tenant ownership is derived from those memberships and
from a validated active institution in the signed Flask session. Client-supplied
tenant headers and arbitrary tenant IDs are ignored or rejected.

The following were implemented:

- `institutions` and `institution_memberships` tables.
- `institution_id` on student-counsellor assignments and activity logs.
- Portable schema migration `c1f2a3b4d5e6` from baseline `9c4d7e2a1f60`.
- PostgreSQL-only RLS migration `d6e5f4a3b2c1` with policies, `FORCE ROW LEVEL
  SECURITY`, helper functions and the non-superuser `pathfinder_app` role.
- Transaction-local GUC propagation for `app.current_user_id`,
  `app.current_tenant_id` and `app.is_authenticated`.
- Signed-session active-school selection and validated tenant endpoints.
- Membership RBAC plus ABAC for account status, active membership, active
  institution, role, ownership, assignment, institution match, consent and
  access permissions.
- Student transfer and school exit that preserve student-owned data while
  revoking former-school access and invalidating sessions.
- SQLite-compatible regression tests and a PostgreSQL direct-SQL RLS harness.

## 2. Safety boundaries

- The original SQLite database at `backend/instance/career_path.db` was not
  modified. Its SHA-256 remained
  `66DA735A29E85BF247940670B89F93416B65EDD16D051CAE78400400A2707D37`.
- No production database, production configuration, `.env`, `wsgi.py` or active
  production `DATABASE_URL` was touched.
- No real student data, public deployment, infrastructure purchase or external
  paid API was used.
- No WSL2, Ubuntu or Docker installation was performed.
- A verified pre-Phase-3 staging rollback point was created before schema work:
  `C:\Users\gajul\AppData\Local\Temp\opencode\phase3_backups\20261124T161509Z\pathfinder_staging_pre_phase3.dump`
  SHA-256: `A3E8C163D27710289847B663394B4BB3EAEF10DD521DA71F23027594A9EA7A5F`.
- The clean Phase 2 load dump used for the final workflow rerun was verified at
  SHA-256 `d0ba37030a0e8592f544525ffd15cd41852f7f15f580f65ab532cb02d4da69b1`.

## 3. Architecture decisions

- `User` remains the global identity. There is no permanent `institution_id` on
  `users` or `student_profiles`.
- Membership roles are `student`, `counsellor` and `institution_admin`;
  statuses are `active` and `inactive`. A partial unique index permits only one
  active student-school membership per user.
- The active institution lives only in the signed Flask session and is
  revalidated against active memberships before each request.
- A global `admin` role alone can manage platform catalogue/accounts but cannot
  read student personal data; an explicit active `institution_admin` membership
  is required.
- Counsellor access additionally requires an active assignment in the same
  institution and student consent.
- An id-only `SECURITY DEFINER` lookup allows unauthenticated login flows to
  resolve an account id without exposing password hashes or granting a SELECT
  policy on `users`.
- RLS checks account status, active institution, active membership, ownership,
  assignment and consent. `FORCE ROW LEVEL SECURITY` is enabled on all
  tenant-owned tables.

## 4. Migrations and rollback

Current staging Alembic head: `d6e5f4a3b2c1`.

Verified sequence:

1. `9c4d7e2a1f60 -> c1f2a3b4d5e6 -> d6e5f4a3b2c1` upgrade.
2. `d6e5f4a3b2c1 -> c1f2a3b4d5e6 -> 9c4d7e2a1f60` downgrade.
3. Re-upgrade to `d6e5f4a3b2c1`.
4. Clean baseline restore followed by upgrade from `9c4d7e2a1f60` to
   `d6e5f4a3b2c1`.

The RLS downgrade drops policies and helper functions with `IF EXISTS`, revokes
table and sequence grants, revokes database connect and drops the
`pathfinder_app` role. The schema downgrade removes Phase 3 columns, indexes,
constraints and tables. Both migrations are guarded for non-PostgreSQL
dialects.

## 5. Evidence

Records are stored under
`C:\Users\gajul\AppData\Local\Temp\opencode\phase3_evidence\`.

| Check | Command / source | Result |
| --- | --- | --- |
| Backend suite | `python -m pytest app/tests -o addopts="" -q` | 110 passed in 138.32s |
| New Phase 3 suite | `python -m pytest app/tests/test_phase3_tenancy.py -o addopts="" -q` | 7 passed |
| Frontend unit tests | `npm test` | 14 passed (4 files) |
| Frontend production build | `npm run build` | built in 23.34s |
| Staging workflow | `python -m scripts.staging_verify --output ...` | 64 passed, 0 failures |
| PostgreSQL RLS security | `python -m scripts.phase3_staging_security --output ...` | 25 passed, 0 failures |
| Alembic head | `python -m flask db current` | `d6e5f4a3b2c1` |
| Python syntax | `python -m compileall -q app migrations scripts` | passed |
| Whitespace check | `git diff --check` | passed |

`phase3_rls_security.json` was produced over direct SQL connections as
`pathfinder_app`, confirmed non-superuser and without `BYPASSRLS`. It verifies:

- RLS and FORCE RLS on tenant-owned tables.
- Global admin without membership cannot read another user or student profile.
- Institution admin sees same-school users/profiles but not cross-school data.
- Forged tenant context grants no cross-school reads.
- Assigned counsellor sees only the assigned student.
- Cross-tenant direct `UPDATE`/`DELETE` affect zero rows.
- `row_security = off` cannot bypass policies.
- Withdrawing consent hides a student profile.
- Transfer revokes former-school access and grants new-school access.
- A deactivated institution grants no student or institution access.

`phase3_staging_workflow.json` verifies the complete student, admin and
counsellor workflow against `pathfinder_staging` after the Phase 3 cutover. The
temporary privileged accounts used by that harness were given a staging-school
membership because Phase 3 intentionally denies student-data access to global
accounts without one.

## 6. Known limitations

- Linux runtime verification is still pending. The existing
  `.github/workflows/linux-driver-check.yml` has not executed on an actual Linux
  runner, so no Linux-specific claim is made.
- The full school invitation/onboarding workflow remains Phase 4. Phase 3
  provides the controlled transfer service and direct membership model only.
- The transfer endpoint is a global-admin, audited operation for this phase;
  Phase 4 will add the request/acceptance workflow.
- Local staging uses HTTP and a throwaway `SECRET_KEY`; TLS, secret storage,
  monitoring and production deployment were not validated.
- No production readiness or launch claim is made.

## 7. Decision

Phase 3's security gate passes on staging: all backend, frontend, build,
workflow and RLS checks are green, and no remaining failure is unexplained.
The implementation was committed as `99d3406` on
`phase/3-multi-tenant-isolation`. The checklist is updated. Phase 4 may proceed
sequentially; production cutover and public deployment remain forbidden without
explicit approval.
