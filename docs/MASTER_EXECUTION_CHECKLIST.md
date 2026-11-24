# Master Execution Checklist — Phases 3 to 6

**Project:** AI-Based Career Guidance and Skill Gap Analysis Platform  
**Starting branch:** `phase/2-postgresql-migration`  
**Starting commit:** `3b29ed3`  
**Working branch:** `phase/4-school-onboarding`
**Database for all validation:** PostgreSQL `pathfinder_staging` only  
**Production cutover:** Forbidden without explicit approval  
**Public deployment:** Forbidden without explicit approval  
**Linux runtime verification:** PENDING until an actual Linux runner succeeds

## Global rules

- Preserve the original SQLite database at `backend/instance/career_path.db`.
- Preserve Phase 2 evidence under `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z`.
- Do not modify production configuration, `.env`, `wsgi.py`, or active `DATABASE_URL`.
- Do not commit secrets, credentials, or production URLs.
- Use additive, reversible Alembic migrations.
- Create a verified backup before each schema-changing phase.
- Run backend tests, frontend tests, production build, staging verification, and phase security tests.
- Record all results truthfully; never fabricate results.
- Do not install WSL2, Ubuntu, or Docker on the Windows host.
- Do not connect to or modify production databases.
- Do not remove individual student functionality.

---

## Phase 3 — Multi-tenant architecture and school data isolation

### Inspection and planning
- [x] Inspect repository, Git state, latest commits, Phase 2 evidence.
- [x] Inspect approved Phase 3 architecture plan and current codebase.
- [x] Create a dedicated Phase 3 branch.
- [x] Create master execution checklist and Phase 3 plan document.
- [x] Create pre-Phase-3 staging backup and record hash.

### Data model and migrations
- [x] Add `institutions` table.
- [x] Add `institution_memberships` table with roles/statuses and constraints.
- [x] Add `institution_id` to assignment and activity-log tables.
- [x] Add portable Alembic schema migration from head `9c4d7e2a1f60`.
- [x] Add PostgreSQL-only RLS migration with functions, policies and FORCE RLS.
- [x] Add idempotent downgrade procedures.
- [x] Add least-privilege `pathfinder_app` staging role script.

### Runtime tenant handling
- [x] Add tenant context service using transaction-local `set_config`.
- [x] Add validated active-school selection in signed Flask session.
- [x] Add tenant endpoints: list, set active, get active, leave school.
- [x] Preserve individual student registration/login/profile flow.
- [x] Auto-select a single active student school; require explicit staff selection.
- [x] Reject arbitrary client-supplied tenant IDs.

### Authorization
- [x] Add membership RBAC decorators/helpers.
- [x] Add ABAC checks for ownership, active membership, assignment, institution match, consent and account status.
- [x] Scope admin student/counsellor views to active institution.
- [x] Scope counsellor access to assigned students in active institution.
- [x] Ensure global admin role alone cannot read student personal data.

### Portability
- [x] Implement controlled student transfer service.
- [x] Implement student school-exit service.
- [x] Invalidate affected sessions on transfer/exit.
- [x] Preserve student-owned profile, recommendations, roadmaps and progress.
- [x] Revoke former school access after transfer/exit.

### Tests and evidence
- [x] Add SQLite-compatible membership/RBAC tests.
- [x] Add PostgreSQL RLS/security tests using non-superuser app role.
- [x] Test individual student without school.
- [x] Test cross-school student, counsellor and administrator denial.
- [x] Test same-school assigned counsellor access.
- [x] Test unassigned student access denial.
- [x] Test forged tenant IDs and altered headers.
- [x] Test direct cross-tenant SQL SELECT/UPDATE/DELETE and RLS bypass attempts.
- [x] Test transfer and school-exit behaviour.
- [x] Run backend tests, frontend tests, production build and staging verification.
- [x] Commit Phase 3 and produce Phase 3 completion report.

---

## Phase 4 — School onboarding and institution management

### Institution registration and verification
- [x] Inspect school-related frontend/API surfaces.
- [x] Define institution registration payload and validation.
- [x] Add institution registration workflow (global-admin only, starts `pending`).
- [x] Add verification status and reviewer workflow with audit logging.
- [x] Prevent unverified, rejected, suspended or inactive institutions from being selected or used.
- [x] Test institution registration and verification.

### Institution administrator dashboard
- [x] Add institution profile view.
- [x] Add student membership and consent visibility.
- [x] Add counsellor membership activation/deactivation.
- [x] Add invitation creation/list/revocation.
- [x] Scope existing assignment management through consent checks.
- [x] Add institution-level progress summary.
- [x] Add relevant activity view.
- [x] Enforce institution isolation on every endpoint.

### Invitations and onboarding
- [x] Add single-use expiring invitation codes/links (hashed at rest, email-bound).
- [x] Support new student registration through invitation.
- [x] Support existing individual student joining a school without duplicate account.
- [x] Support counsellor invitations; school admins only through explicit global-admin grant.
- [x] Test invitation reuse, wrong email and forbidden admin role.

### Consent and privacy
- [x] Add student-school participation consent.
- [x] Add counsellor-access consent/authorization.
- [x] Add guardian-consent workflow fields and gating.
- [x] Add access/correction/withdrawal/deletion request workflows.
- [x] Avoid unlimited access from school membership alone.
- [x] Revoke school staff access and assignments on consent withdrawal.

### Tests and evidence
- [x] Backend workflow tests.
- [x] Frontend dashboard tests.
- [x] Production build.
- [x] Staging verification.
- [x] Cross-school and authorization security tests.
- [x] Commit Phase 4 and produce report.

---

## Phase 5 — Complete career guidance, AI/ML and student experience

### Assessment and profile
- [ ] Review existing questionnaire and profile fields.
- [ ] Extend assessment to cover boards, states, subjects, streams, goals and learning preferences.
- [ ] Keep marksheet upload optional.
- [ ] Add clear validation and minimal data collection.
- [ ] Test assessment flows.

### Recommendation engine
- [ ] Review existing hybrid/rule/ML engine and evaluation evidence.
- [ ] Improve explainable scoring without replacing working logic unnecessarily.
- [ ] Add transparent fallback for insufficient data.
- [ ] Store/display explanation inputs and scores.
- [ ] Never fabricate model metrics or validation claims.

### Skill-gap and roadmap
- [ ] Improve beginner/intermediate/advanced comparison.
- [ ] Explain why each skill is needed.
- [ ] Add roadmap stages, milestones, practice, projects and resources.
- [ ] Preserve progress on regeneration.
- [ ] Allow counsellor review/update where authorized.

### India-wide catalogue
- [ ] Extend career/course/pathway/eligibility catalogue.
- [ ] Add source name, source URL, last-verified date and applicable conditions.
- [ ] Label unverified/outdated records clearly.
- [ ] Keep catalogue separate from student-specific data.
- [ ] Do not invent admission criteria, cutoffs or dates.

### Student dashboard and frontend
- [ ] Show profile completion, assessment status, recommendations, explanations, skill gaps, roadmap, progress and guidance.
- [ ] Improve responsive/accessible UI.
- [ ] Remove placeholder pages/fake buttons in completed workflows.
- [ ] Add frontend tests.

### Admin management
- [ ] Add catalogue management tools for authorized platform admins.
- [ ] Add audit logs for privileged operations.
- [ ] Test authorization on all privileged operations.

### Tests and evidence
- [ ] Backend/ML tests.
- [ ] Frontend tests and production build.
- [ ] Staging verification.
- [ ] Security tests.
- [ ] Commit Phase 5 and produce report.

---

## Phase 6 — Production readiness and public deployment preparation

### Deployment architecture
- [ ] Design AWS Mumbai (`ap-south-1`) architecture, subject to approval.
- [ ] Document frontend/CDN, backend, managed PostgreSQL, Redis, workers, object storage, monitoring, backups, WAF and rate limiting.
- [ ] Prepare cost estimate in INR with explicit assumptions; do not invent live prices.
- [ ] Do not purchase or provision infrastructure.

### Security review
- [ ] Review authentication, password hashing, sessions, CSRF, rate limiting.
- [ ] Review tenant isolation and API authorization.
- [ ] Review SQL injection, XSS, upload validation, secrets, reset flow, logging and dependencies.
- [ ] Fix or document each finding.

### Database reliability
- [ ] Document automated backups and retention requirements.
- [ ] Verify restore testing procedure.
- [ ] Verify migration verification and rollback procedure.
- [ ] Add health checks and connection management guidance.

### Performance and reliability
- [ ] Test API response behaviour and error handling.
- [ ] Test concurrent access only if infrastructure is available; otherwise mark pending.
- [ ] Document frontend performance observations truthfully.

### Privacy and legal readiness
- [ ] Prepare privacy notice and DPDP readiness checklist.
- [ ] Document consent, guardian consent, access, correction, withdrawal, deletion, retention and incident response.
- [ ] State clearly that professional legal review is required.

### Final report
- [ ] Classify every final item as Completed and verified / Implemented but not fully verified / Pending external dependency / Not implemented.
- [ ] State readiness level: development, staging, production deployment, public launch.
- [ ] Include Linux runtime status.
- [ ] Include all commits, branches, test results and remaining issues.
- [ ] Do not label production-ready or launch-ready without explicit verification and approval.
