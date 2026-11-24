# Phase 3 Implementation Plan — Multi-Tenant Architecture and School Data Isolation

**Status:** Approved for implementation  
**Branch:** `phase/3-multi-tenant-isolation`  
**Base commit:** `3b29ed3`  
**Baseline Alembic head:** `9c4d7e2a1f60`  
**Database:** PostgreSQL `pathfinder_staging` only  
**Production cutover:** Not permitted  
**Linux runtime verification:** PENDING

## 1. Architecture findings

- `users.email` is globally unique, so `users` is already a suitable global identity table.
- `users.role` is a global string (`student`, `admin`, `counsellor`) and `roles_required()` checks only role/active state.
- No institution or membership table exists.
- `StudentProfile` is one-to-one with `User`; this is the correct portability anchor.
- `StudentCounsellorAssignment` has no school scope.
- Admin endpoints query all students globally.
- Counsellor endpoints rely on assignments but not institution match.
- The test suite uses in-memory SQLite and cannot validate PostgreSQL RLS.
- Staging currently connects as `postgres`; RLS is ineffective for superusers/table owners, so RLS tests must use a dedicated non-superuser application role.

## 2. Target model

### New tables
- `institutions`: id, name, unique code, type, active flag, timestamps.
- `institution_memberships`: user, institution, membership role, status, timestamps; roles are `student`, `counsellor`, `institution_admin`; statuses are `active`, `inactive`.

### Added columns
- `student_counsellor_assignments.institution_id`
- `activity_logs.institution_id`

### Deliberately unchanged
- No permanent `institution_id` on `users`.
- No permanent `institution_id` on `student_profiles`.
- Student/counsellor data remains attached to the global profile and membership; this preserves portability.

## 3. Tenant selection

- Active institution is stored in the signed Flask session after validation against `institution_memberships`.
- A student with one active school membership is auto-selected on login.
- A student without a school remains an individual student and keeps the existing workflow.
- Staff with multiple institutions must explicitly select an active institution.
- Client headers cannot choose a tenant.

## 4. RLS design

- Add transaction-local settings:
  - `app.current_user_id`
  - `app.current_tenant_id`
  - `app.is_authenticated`
- Add fixed-search-path `SECURITY DEFINER` helper functions:
  - current user/tenant accessors;
  - active membership checks;
  - student-profile, roadmap and counsellor access checks;
  - visible-user checks.
- Enable RLS and `FORCE ROW LEVEL SECURITY` on user-facing and tenant-owned tables.
- Reference catalogue tables remain non-tenant.
- A non-superuser role `pathfinder_app` runs the staging application during RLS verification; migrations run as the administrative role.

## 5. RBAC and ABAC

- Keep `roles_required()` for global account class.
- Add membership role checks and tenant-required checks.
- Combine account status, active membership, active institution, membership role, ownership, assignment, institution match and consent/access permissions.
- A global `admin` account alone must not access student personal data; it needs an explicit `institution_admin` membership for school data.

## 6. Portability

- Transfer: deactivate old membership, create/reactivate new membership, invalidate sessions, preserve student-owned records, revoke former school access.
- Exit: deactivate membership, retain account/profile/recommendations/roadmaps/progress, revoke school staff access.
- Full cross-school transfer request workflow is Phase 4; Phase 3 implements the controlled service plus staging verification.

## 7. Migrations and rollback

1. Portable schema migration from `9c4d7e2a1f60`:
   - create tables and columns;
   - add constraints/indexes;
   - no destructive changes.
2. PostgreSQL RLS migration:
   - helper functions, policies, RLS and FORCE RLS;
   - dialect guard for SQLite;
   - reversible downgrade.
3. Pre-migration staging dump and SHA-256 recorded.
4. Rollback: downgrade RLS migration, then schema migration, or restore pre-migration dump.

## 8. Tests

- SQLite-compatible: membership constraints, tenant service, decorators, individual student flow, transfer/exit logic.
- PostgreSQL staging: cross-school denial, same-school access, unassigned denial, forged tenant IDs, direct cross-tenant SQL SELECT/UPDATE/DELETE, `row_security = off` attempt, transfer/exit isolation.
- All RLS tests connect as `pathfinder_app`, never as superuser/owner.

## 9. Deliverables

- Code and migrations.
- Staging evidence JSON.
- Backend/frontend/build results.
- Security test results.
- Phase 3 completion report.
- Linux runtime verification remains pending unless an actual Linux runner succeeds.
