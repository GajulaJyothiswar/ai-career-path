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
- [x] Reviewed existing questionnaire and profile fields.
- [x] Extended assessment with optional subjects, streams and career goals; boards, states and learning preferences were already present.
- [x] Kept marksheet handling optional: explicit boolean preference and optional note only, no file upload or storage.
- [x] Added curated-option validation, explicit boolean validation, text limits and percentage-only finalisation.
- [x] Tested minimal, rich and invalid assessment payloads through the API.

### Recommendation engine
- [x] Reviewed hybrid/rule/ML engine and retained the existing calibrated-model evidence with its synthetic-data caveat.
- [x] Added traceable rule components and a capped optional-context component without retraining or replacing the engine.
- [x] Added an explicit limited-data reason when few optional signals are supplied.
- [x] Stored and displayed `score_breakdown` and `explanation_inputs`; older rows remain readable with null values.
- [x] Did not fabricate model metrics, real-world accuracy or validation claims.

### Skill-gap and roadmap
- [x] Added suggested proficiency levels: core = advanced, important = intermediate, helpful = beginner.
- [x] Added `why_needed` and `next_step` explanations to matching and missing skills.
- [x] Added explicit roadmap task kinds: milestone, practice, project, resource and review.
- [x] Preserved existing roadmap idempotency and completed-task progress on regeneration.
- [x] Preserved existing authorised counsellor review/update workflows without weakening assignment checks.

### India-wide catalogue
- [x] Retained the existing career/course/pathway/eligibility catalogue and added structured source metadata.
- [x] Added source name, source URL, last-verified date and applicable conditions to pathways, careers, courses and resources.
- [x] Added indicative/admin-verified labels and freshness labels derived only from explicit verification dates.
- [x] Kept catalogue records separate from student-specific data and tenant state.
- [x] Retained indicative caveats; no admission cutoffs, criteria or dates were invented.

### Student dashboard and frontend
- [x] Showed assessment status, optional-guidance prompts, recommendation explanations, skill-gap reasons, roadmap task kinds and progress.
- [x] Preserved the responsive layout and added labelled/hinted controls; a dedicated accessibility audit remains Phase 6 work.
- [x] Confirmed completed workflows use live APIs; only an unused `RoleHome.jsx` placeholder remains outside routing.
- [x] Added pure helper tests and ran the frontend suite plus production build.

### Admin management
- [x] Extended authorised admin catalogue forms with source metadata fields and labels.
- [x] Retained activity logging for catalogue create/update/delete operations.
- [x] Tested admin-only access, student denial and transactional rejection of invalid source dates/URLs.

### Tests and evidence
- [x] Backend/ML and Phase 5 service/API tests.
- [x] Frontend tests and production build.
- [x] PostgreSQL staging workflow with Phase 5 checks.
- [x] PostgreSQL RLS/security harness.
- [x] Commit Phase 5 and produce report.

---

## Phase 6 — Production readiness and public deployment preparation

### Deployment architecture
- [x] Designed AWS Mumbai (`ap-south-1`) architecture in `PHASE_6_IMPLEMENTATION_PLAN.md`, subject to approval.
- [x] Documented frontend/CDN, backend, managed PostgreSQL, Redis, workers, object storage, monitoring, backups, WAF and rate limiting as a proposal only.
- [ ] Prepare cost estimate in INR with explicit assumptions; the plan contains a formula only, not invented live prices.
- [x] Confirmed that no infrastructure was purchased or provisioned.

### Security review
- [ ] Review authentication, password hashing, sessions, CSRF, rate limiting.
- [ ] Review tenant isolation and API authorization.
- [ ] Review SQL injection, XSS, upload validation, secrets, reset flow, logging and dependencies.
- [x] Documented each finding in `PHASE_6_FINAL_REPORT.md`; remediation remains gated before production approval.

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
- [x] Stated clearly in the Phase 6 plan that qualified professional legal review is required before public launch.

### Final report
- [x] Classified every final item in `PHASE_6_FINAL_REPORT.md` using the four required statuses.
- [x] Stated readiness levels for development, staging, production deployment and public launch.
- [x] Included Linux runtime status: pending an actual Linux runner.
- [x] Included all commits, branches, test results and remaining issues.
- [x] Did not label the system production-ready or launch-ready without explicit verification and approval.
