# Phase 4 Completion Report — School Onboarding and Institution Management

**Branch:** `phase/4-school-onboarding`  
**Base commit:** `b5ceeb5`  
**Database used for all runtime validation:** PostgreSQL `pathfinder_staging` only  
**Production cutover/public deployment:** not performed and not authorised  
**Linux runtime verification:** still pending an actual Linux runner

## 1. Scope delivered

Phase 4 adds verified school onboarding without weakening the Phase 3 tenant boundary.

- Global admins can register institutions. New registrations always start as `pending`; they are not selectable or usable until reviewed.
- Global admins can verify, reject or suspend institutions and explicitly grant `institution_admin` membership to an existing active platform admin.
- Institution admins can view their profile, members, summary, activity and privacy requests, and can create/list/revoke invitations.
- Invitations are single-use, expiring, email-bound and stored only as SHA-256 lookup hashes. Only `student` and `counsellor` roles can be invited; `institution_admin` is granted only by the explicit audited global-admin endpoint.
- New students can register through a student invitation; existing students and counsellors can accept invitations without duplicate accounts. Anonymous invitation mutations do not require CSRF; authenticated invitation mutations do. The SPA refreshes a stale CSRF token for invitation mutations instead of suppressing recovery.
- Student school consent now gates school-admin reads and counsellor reads separately. Guardian consent fields are stored and enforced.
- Consent withdrawal revokes school staff access, deactivates assignments and invalidates sessions while preserving student-owned data.
- Students can submit scoped access/correction/withdrawal/deletion requests; institution admins can review only requests belonging to their active verified school.
- Frontend workflows were added for tenant selection, school administration, consent management and invitation acceptance/registration.

## 2. Data model and migrations

Two additive Alembic revisions were created and applied to `pathfinder_staging`:

| Revision | Purpose |
| --- | --- |
| `e4a1b2c3d4e5` | Institution verification/contact fields, `institution_invitations`, `student_school_consents`, `privacy_requests`. Existing institutions are backfilled to `verified`. |
| `f5b2c3d4e5f6` | PostgreSQL-only helper functions, RLS policies, FORCE RLS and least-privilege grants. No-op on non-PostgreSQL dialects. |

The staging head is `f5b2c3d4e5f6`.

Migration rollback was rehearsed on `pathfinder_staging`:

- `f5b2c3d4e5f6 → e4a1b2c3d4e5`
- `e4a1b2c3d4e5 → d6e5f4a3b2c1`
- `d6e5f4a3b2c1 → head`

A defect found during rehearsal was fixed: the first downgrade draft revoked Phase 3 table grants and disabled RLS on `institutions`/`institution_memberships`. The migration now preserves Phase 3 grants, re-asserts them on upgrade, and re-enables RLS/FORCE RLS idempotently.

Pre-Phase-4 rollback evidence:

- Manifest: `C:\Users\gajul\AppData\Local\Temp\opencode\phase4_backups\20261124T113619Z\manifest.json`
- Staging dump SHA-256: `b8a549e5267a2fdf8c48818e2652fb05bf7188ab0ce55f367dc27a3126c562dc`
- Original SQLite SHA-256 before and after Phase 4: `66DA735A29E85BF247940670B89F93416B65EDD16D051CAE78400400A2707D37` (unchanged)

## 3. Authorization model

- Active institution continues to come only from the signed Flask session and is revalidated against membership, account status and institution verification on every request.
- Arbitrary client tenant headers or body IDs are not trusted.
- Staff access requires an active membership, verified institution, and active student consent. Counsellors additionally require assignment and `counsellor_access = true`.
- Global admin role alone does not grant access to student personal data.
- Transaction-local GUCs are used for app identity, active tenant and invitation context. `app.current_invitation_id` is reset by `apply_settings()`.
- Schemas with RLS and FORCE RLS are exercised by the dedicated non-superuser `pathfinder_app` role.

## 4. Verification evidence

Evidence directory: `C:\Users\gajul\AppData\Local\Temp\opencode\phase4_evidence`

| Check | Command / evidence | Result |
| --- | --- | --- |
| Backend suite | `python -m pytest app/tests -q` | 122 collected, all passed |
| Phase 4 workflow tests | included in backend suite | passed |
| Frontend tests | `npm test` | 20 passed, 5 files |
| Frontend production build | `npm run build` | succeeded |
| Staging workflow | `python -m scripts.staging_verify` | 86 passed, 0 failures |
| PostgreSQL RLS/security | `python -m scripts.phase3_staging_security` | 34 passed, 0 failures |
| Alembic cycle | downgrade → upgrade → head | passed at `f5b2c3d4e5f6` |
| SQLite preservation | SHA-256 comparison | unchanged |

Evidence files:

- `phase4_evidence/staging_workflow.json` — 86 checks, all passed.
- `phase4_evidence/rls_security.json` — 34 checks, all passed.

Final backend rerun: 122 tests collected and passed with no failures.

## 5. Known limitations

- Linux runtime verification remains pending. No actual Linux runner, SSH target or CI job was available; no claim is made about Linux behaviour.
- No production database, production configuration, public deployment or infrastructure purchase was performed.
- Invitation delivery is represented by a one-time code shown once in the admin UI; external email sending is not configured in this phase.
- The institution model default remains `verified` for backward compatibility with Phase 3 fixtures; the registration endpoint always creates `pending` institutions explicitly.

## 6. Rollback procedure

1. Restore the pre-Phase-4 staging dump from the manifest above (or recreate staging from that dump).
2. Downgrade migrations with:
   - `flask db downgrade e4a1b2c3d4e5`
   - `flask db downgrade d6e5f4a3b2c1`
3. Remove Phase 4 frontend routes/components and API registrations from the Phase 4 commit revert.
4. Confirm staging head is `d6e5f4a3b2c1` and rerun the Phase 3 staging and RLS harnesses.
5. Do not touch the original SQLite database or any production resource.
