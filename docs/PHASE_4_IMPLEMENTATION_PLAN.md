# Phase 4 Implementation Plan — School Onboarding and Institution Management

**Branch:** `phase/4-school-onboarding`  
**Starting commit:** `b5ceeb5`  
**Starting Alembic head:** `d6e5f4a3b2c1`  
**Database for all validation:** PostgreSQL `pathfinder_staging` only  
**Production cutover / public deployment:** Forbidden without explicit approval  
**Linux runtime verification:** PENDING until an actual Linux runner succeeds

## 1. Scope

Phase 4 adds the school-facing workflows that Phase 3 deliberately deferred. It
must preserve individual student accounts, signed-session tenant selection and
the Phase 3 RLS/RBAC/ABAC security boundary.

Implemented surfaces:

1. Institution registration and global-admin verification review.
2. Institution administrator dashboard data and membership management.
3. Single-use, expiring invitations for students and counsellors.
4. Student participation consent, counsellor-access consent and guardian hooks.
5. Privacy request workflows for access, correction, withdrawal and deletion.
6. Frontend institution selector, invitation UI and consent/privacy UI.
7. Backend workflow tests, frontend component tests and staging security checks.

## 2. Data model

All changes are additive and reversible.

### `institutions` extensions

- `verification_status`: `pending`, `verified`, `rejected` or `suspended`.
- `verification_notes`, `verified_by_id`, `verified_at`.
- `registered_by_id`, `contact_email`, `contact_phone`, `address`, `website`,
  `state`, `district`.
- Existing rows are backfilled to `verified`; new registrations start `pending`.
- Unverified, rejected, suspended or inactive institutions cannot be selected,
  cannot grant staff access and cannot be used as the active tenant.

### `institution_invitations`

- Bound to one institution, one invited email and one membership role
  (`student` or `counsellor`).
- Stores only a hash of a high-entropy single-use code.
- `expires_at`, `consumed_at`, `revoked_at`, `created_by_id`, `accepted_by_id`.
- Codes are returned once at creation; list/revoke endpoints never return them.

### `student_school_consents`

- One active consent record per student/institution.
- Records school participation, data sharing, counsellor access, guardian
  requirement, guardian details and timestamps.
- Withdrawal creates a closed record; re-granting creates a new active record.
- School staff access requires an active consent record in addition to global
  `users.consent_data_collection`.

### `privacy_requests`

- Student-owned requests for `access`, `correction`, `withdraw_consent` and
  `delete`.
- `status`: `pending`, `in_progress`, `completed`, `rejected`.
- Store the requested change/reason, reviewer, resolution and timestamps.
- Students may create and view only their own requests. Authorized institution
  administrators may review only requests from active students in their active
  institution.

## 3. API design

### Global admin institutions

- `POST /api/admin/institutions` — register a pending institution.
- `GET /api/admin/institutions` — list/filter institutions for review.
- `GET /api/admin/institutions/<id>` — review details.
- `PATCH /api/admin/institutions/<id>/verification` — verify, reject or suspend.

### Institution administration

- `GET /api/admin/institution/profile` — active institution profile and summary.
- `GET /api/admin/institution/members` — student/counsellor membership list.
- `PATCH /api/admin/institution/members/<membership_id>` — deactivate/reactivate
  a counsellor membership; student transfers still use the Phase 3 endpoint.
- `GET /api/admin/institution/summary` — progress counts scoped to active school.
- `GET /api/admin/institution/activity` — activity scoped to active school.

### Invitations and onboarding

- `POST /api/admin/institution/invitations` — create student/counsellor invite.
- `GET /api/admin/institution/invitations` — list active/expired/revoked invites.
- `POST /api/admin/institution/invitations/<id>/revoke` — revoke an invite.
- `GET /api/invitations/<code>` — inspect an invitation without revealing
  personal data.
- `POST /api/invitations/<code>/accept` — authenticate first if needed, then
  join an existing account or create a new student account through the same
  validated registration path.
- `POST /api/invitations/<code>/register` — create a new student account and
  accept in one request.

### Consent and privacy

- `GET /api/me/consents` — current account's consent records.
- `POST /api/me/consents/school` — grant/update active school consent, including
  guardian fields.
- `POST /api/me/consents/<id>/withdraw` — withdraw consent.
- `GET /api/me/privacy-requests` and `POST /api/me/privacy-requests`.
- `GET /api/admin/institution/privacy-requests` and
  `PATCH /api/admin/institution/privacy-requests/<id>` for scoped review.

## 4. Security rules

- Active institution comes only from the signed session and is revalidated on
  every request; no client tenant header is trusted.
- Every institution-scoped endpoint requires global role + active membership +
  active verified institution.
- Global admin role alone cannot read student personal data or institution
  activity. An explicit active `institution_admin` membership is required.
- Invitation codes are hashed at rest, expire, are single-use, are bound to an
  email and are revoked on membership changes where appropriate.
- Student school participation consent and counsellor-access consent are
  enforced in both application authorization and PostgreSQL RLS.
- Deleting a privacy request is never used as a substitute for controlled data
  retention: deletion requests are reviewed and audited, not silently applied.
- RLS policies are added for all new tables with `FORCE ROW LEVEL SECURITY` on
  PostgreSQL; downgrades are idempotent.

## 5. Migration plan

1. `e4a1b2c3d4e5` — schema: institution verification fields, invitations,
   consents, privacy requests, indexes, constraints and existing-row backfill.
2. `f5b2c3d4e5f6` — PostgreSQL: update tenant helpers for verification and
   consent, add policies/FORCE/grants for new tables, idempotent downgrade.

## 6. Verification gates

- Verified pre-change staging backup and hash.
- Alembic upgrade/downgrade/upgrade cycle.
- Backend test suite including new Phase 4 workflow/security tests.
- Frontend unit tests and component tests.
- Frontend production build.
- Staging workflow harness against `pathfinder_staging`.
- PostgreSQL RLS harness as `pathfinder_app`, including unverified institution,
  expired/revoked invitation, consent withdrawal and cross-school denial.
- SQLite original hash unchanged.
- Commit with Phase 4 completion report.
