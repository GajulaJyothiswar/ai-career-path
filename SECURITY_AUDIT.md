# Security and Implementation Audit — PathFinderAI

**Date:** 2026-11-24  
**Scope:** Final hardening and verification pass covering ML/service tests, admin catalogue management, password-reset/HTTPS security, counsellor-note concurrency, feedback-consent cleanup, final demonstration readiness, and all backend/frontend checks.

## Executive summary

All five requested priority areas were implemented. The full backend suite (**86 tests in 316.54s**), frontend suite (**13 tests**), production build, migration upgrade/downgrade/upgrade on a copy of the existing database, foreign-key integrity checks, and all three role paths (student, admin, counsellor) passed.

The application is **not certified production-ready**. The remaining items are deployment-specific controls, distributed rate limiting, product limitations, and the curated-synthetic nature of the ML evaluation. They are not failures of the tests that were run.

---

## Implemented work

### Priority 1 — Dedicated ML and domain-service tests

Added `backend/app/tests/test_ml_engine.py` and related rule/seed tests. These exercise the real services and seeded catalogue; ML branches are made deterministic with narrow monkeypatches. No test retrains the model, overwrites production artefacts, invents accuracy numbers, or replaces recommendations with hardcoded output.

Coverage includes:

- deterministic training-data generation from the curated archetypes;
- shared `vector_from_profile` feature encoding used by training and inference;
- academic eligibility bands used by the rule engine;
- rule scoring and human-readable reasons;
- profile-dependent recommendation ordering;
- hybrid score composition (`RULE_WEIGHT = 0.65`, `ML_WEIGHT = 0.35`) and explanations;
- rules-only branch and graceful fallback when the model artefact is unavailable;
- weighted skill-gap calculation (`core=3`, `important=2`, `helpful=1`);
- deterministic roadmap generation, idempotency, and preserved task progress.

`backend/app/ml/models/evaluation.json` and `/api/recommendations/model-status` remain the source of truth for model metadata and caveats.

### Priority 2 — Admin catalogue management

Added `backend/app/services/catalogue_service.py`, admin-only catalogue routes, `frontend/src/api/admin.js`, and `frontend/src/pages/admin/CatalogueManager.jsx`. The old six-field career editor was removed from `AdminDashboard.jsx`.

Implemented:

- career pathways, careers, courses, skills, learning resources, eligibility, and required skills;
- validated create/update/delete for each catalogue entity;
- slug, choice, URL, state-applicability, source-reference, text-length, and duplicate checks before mutation;
- `verified` careers require a source reference; otherwise records remain `indicative`;
- required skills are replaced as a validated list with allowed importance choices and priority values;
- hard delete of a career with recommendations, skill-gap reports, or roadmaps is blocked with HTTP 409 `catalogue_in_use`; deactivation is the safe alternative;
- linked pathways/courses/resources cannot be deleted while referenced;
- every successful catalogue mutation commits once and writes an activity log;
- tests read the database after writes to verify persisted changes, not just HTTP responses.

Added `backend/app/tests/test_admin_catalogue.py` with 5 tests covering CRUD, validation, relationship cleanup, verification rules, in-use deletion protection, and DB state verification.

### Priority 3 — Reset-token and HTTPS security

**Reset-token handling**

- Tokens remain 256-bit `secrets.token_urlsafe(32)` values; only SHA-256 hashes are stored.
- Expiry is enforced and an expired token is consumed; single-use is enforced; a new request invalidates older tokens; success increments `session_version` and clears sessions.
- `ForgotPassword.jsx` no longer places the token in a URL. It uses `navigate('/reset-password', { state: { token } })` only as a development convenience.
- `ResetPassword.jsx` provides a manual token input, accepts router state, scrubs legacy `?token=` from the address bar, and never writes the token back into a URL.
- `frontend/index.html` sets `<meta name="referrer" content="no-referrer">`.
- The emailed instructions tell the user to paste the one-time token into the form and not put it in a URL.
- `validated_email()` is applied to register, verify-email, resend-otp, login, and forgot-password.
- Unknown-email password-reset requests return the generic message and never leak `dev_token`.

**Deployment hardening**

- Production forces `SESSION_COOKIE_SECURE`, `REMEMBER_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE`.
- Production enables `FORCE_HTTPS` (HTTP 308 redirect) and HSTS by default; HSTS options are configurable.
- `TRUSTED_HOSTS` uses Flask 3 native Host validation.
- `TRUST_PROXY_HEADERS` is opt-in; ProxyFix is installed only when explicitly enabled behind a trusted TLS-terminating proxy that overwrites `X-Forwarded-*` headers.
- `.env.example` documents all new deployment variables.

**Auth protections retained**

- CSRF remains session-backed with a readable mirror cookie and `X-CSRF-Token`; public auth endpoints remain exempt and rate-limited.
- Rate limiting remains SQLite-backed via `RateLimitCounter`; no new dependency was added.
- `backend/app/tests/test_security.py` now has 19 tests, including consumed-token replay, expired-token POST, malformed email input, unknown-email `dev_token` absence, and reset-token GET/POST rate-limit coverage.
- `backend/app/tests/test_config.py` verifies production secure cookies, HTTPS redirect, HSTS, trusted-host rejection, and ProxyFix opt-in.

### Phase 1 production hardening (2026-11-24)

- Environment selection fails closed: no implicit development fallback, unknown environments are rejected, and production requires a long secret, explicit database URL, non-wildcard trusted hosts, HTTPS/HSTS, secure cookies, explicit CORS and no development conveniences.
- The WSGI entry point no longer starts the Flask development server by default; an explicit `PF_DEV_SERVER=1` is required and binds to `127.0.0.1`.
- Security headers and a 1 MiB request-body limit were added, with a structured JSON 413 response.
- `verify-email` no longer returns account details from an unauthenticated endpoint.
- Login rotates the CSRF token, the frontend clears its cached token, and the API client reuses cached tokens for later mutations.
- Account status changes invalidate existing sessions via `session_version`.
- Reset-token verification is POST-only and accepts the token in a JSON body, not a URL.
- Counsellor note edits/deletes re-check the active assignment, so a revoked assignment blocks further access.
- Error logging and responses no longer expose raw SQLAlchemy errors or exception messages.
- Verification after these changes: 100 backend tests passed in 89.37s, 14 frontend tests passed, and the production build succeeded in 15.05s. See [docs/PHASE_1_REPORT.md](docs/PHASE_1_REPORT.md).

### Priority 4 — Counsellor note concurrency and validation

- `GuidanceNote.version` was added with a default/backfill of 0.
- PATCH/DELETE accept `expected_version` from JSON, query string, or `If-Match`.
- Writes use conditional SQLAlchemy `UPDATE`/`DELETE` against both owner and version. A stale write returns HTTP 409 `note_version_conflict`; fresh retries succeed.
- Updates increment the version and refresh the returned note; deletes remove only the expected version.
- Notes are validated with shared 1–3000 character trimming/length rules; `expected_version` must be a non-negative integer.
- Non-owner edits/deletes remain 404.
- The frontend snapshots `version`, sends it on edit/delete, and on 409 reloads the latest text or delete target and asks the counsellor to review and retry.
- Modal Escape/overlay dismissal is guarded while a save/delete is in flight, and double submits are blocked.
- Legacy clients that omit `expected_version` still work and still increment the version.
- `backend/app/tests/test_counsellor_notes.py` has 5 tests covering version start, stale update/delete conflicts, fresh retry, validation, backward compatibility, and non-owner rejection.

### Priority 5 — Consent cleanup

- Student feedback consent is strict on both frontend and backend: only the literal boolean `true` is accepted. Truthy strings, missing values, and `None` are rejected with `consent_required`.
- `StudentFeedback.consent_given` remains the authoritative per-submission field.
- `User.consent_feedback` was confirmed unused by application logic, frontend, and tests and was removed from the model and registration payload.
- Added migration `9c4d7e2a1f60_note_versions_and_consent_cleanup.py` (down revision `b8f1c2d3a4e5`) adding `guidance_notes.version` and dropping `users.consent_feedback`.
- Added backend regression tests for strict feedback consent and for registration ignoring any legacy `consent_feedback` payload field.

### Final demonstration audit fixes

- Admin catalogue CRUD now manages `related_interests`, `related_strengths` and `career_opportunities` — the fields worth up to 50 rule points — with validation against the questionnaire option lists.
- Hybrid ranking now sets `ml_available` only when an active career receives a usable probability. Records that fall back to rules are labelled `rules-only-v1`.
- Rule matching recognises compound pathway categories such as `Professional / Design` and `Professional / Agriculture`.
- Roadmap generation adds reinforcement tasks for reported core/important skills, not only helpful skills.
- A routine catalogue reseed no longer overwrites admin edits; `--force` remains the explicit reset.
- Account deletion, admin search, model-status rendering, roadmap actions and active-roadmap counts were corrected in the UI.
- The shipped SQLite demo database was upgraded to the current migration head and no longer contains stale recommendation explanations.

---

## Verification evidence

All commands were run from the project directories on 2026-11-23 and repeated for the final demonstration audit on 2026-11-24.

| Check | Result |
| --- | --- |
| `python -m pytest app/tests -o addopts="" -q` | **86 passed in 316.54s** |
| `npm test` | **13 passed** across 4 files |
| `npm run build` | **Succeeded**; no chunk exceeded Vite's default warning threshold |
| `python -m flask --app wsgi.py db heads` | Single head **`a6b7c8d9e0f1`** on the current branch |
| Migration copy: `974bb633b3b1 -> b8f1c2d3a4e5 -> 9c4d7e2a1f60` | Passed; `users.session_version` and `guidance_notes.version` present, `users.consent_feedback` absent |
| Migration downgrade `9c4d7e2a1f60 -> b8f1c2d3a4e5` and upgrade again | Passed on the copy |
| Migrated DB `PRAGMA foreign_key_check` | `[]` — no violations |
| Role checks: `python -m pytest app/tests/test_privileged.py app/tests/test_admin_catalogue.py app/tests/test_counsellor_notes.py app/tests/test_student.py app/tests/test_recommendations.py -o addopts="" -q` | **28 passed in 162.44s** — student, admin, and counsellor paths including RBAC matrix, admin catalogue CRUD, counsellor assignment gating/note concurrency, and student recommendation/gap/roadmap/feedback flows |
| Demo DB safety | `backend/instance/career_path.db` remains at baseline head `9c4d7e2a1f60` with SHA-256 `66DA735A29E85BF247940670B89F93416B65EDD16D051CAE78400400A2707D37`. Later tenant/onboarding/guidance migrations were applied only to PostgreSQL `pathfinder_staging`, now at `a6b7c8d9e0f1`. |

---

## Remaining risks and limitations

1. **Deployment controls must be verified in the real environment.** HTTPS/TLS termination, cookie `Secure` behavior, `TRUSTED_HOSTS`, and HSTS are implemented at application level, but the actual reverse proxy configuration still needs validation.
2. **ProxyFix must be used carefully.** Enable `TRUST_PROXY_HEADERS=true` only behind a trusted proxy that overwrites (not appends) `X-Forwarded-*`; otherwise a client can spoof scheme or IP.
3. **Rate-limiter scope.** The limiter is per-process and SQLite-backed. Multiple workers keep separate counters. A reverse proxy/WAF limiter is still needed for distributed enforcement. `client_ip()` uses `request.remote_addr`; without trusted proxy headers, proxied traffic may share one bucket.
4. **Public auth CSRF exemption.** Login, registration, verification, and reset endpoints cannot rely on an existing session and are rate-limited instead of CSRF-protected.
5. **XSS assumption.** The CSRF transport assumes the SPA can read the mirror cookie. Any XSS able to read cookies or call the API would defeat CSRF protection; output escaping and dependency hygiene remain important.
6. **Development token convenience.** `dev_otp`/`dev_token` are still returned when `DEV_OTP_TO_CONSOLE=true`; production forces it off. The token no longer travels in a URL, but the development JSON/console exposure is intentional for no-SMTP demos.
7. **Counsellor task notes.** Task-level counsellor notes are stored, editable by counsellors, and rendered to students on the roadmap page. Concurrency applies only to `GuidanceNote`, not to task notes.
8. **Admin catalogue scope.** Catalogue management now provides validated CRUD and eligibility/required-skill management, but it is not a full content-management workflow with approvals, version history, or scheduled publishing.
9. **ML metrics are curated-synthetic.** The reported evaluation describes controlled archetype variations, not real-world accuracy. Do not present the scores as admissions, placement, or success probabilities.
10. **Frontend test scope.** Frontend tests cover utilities and axios/CSRF behavior (25 tests across 6 files after Phase 5). No component tests were added for the catalogue manager or reset-token UI; those paths were verified through API/staging tests, the production build and manual design review, not component-level automation.
11. **Roadmap slug.** The route slug can change between recommendation selection and roadmap generation, so a rapid UI change could generate a roadmap for a different career than the card originally clicked.

---

## Conclusion

Every requested remediation item in this round was implemented and the complete verification set passed. The remaining risks are deployment, product, and honesty/caveat limitations rather than incomplete priority items. **Do not describe this build as production-ready until the deployment and product gaps above are addressed.**
