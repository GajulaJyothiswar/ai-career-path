# Final testing report — PathFinderAI

**Date:** 2026-11-24  
**Environment:** Windows, Python 3.14.4, Node.js v24.15.0, npm 11.12.1  
**Scope:** Requirement audit, role verification, integration checks, database/ML verification, bug fixes, final automated tests, production build, and Windows local startup check.

> This report records checks actually executed for the college demonstration. It is not a production-readiness certification. Deployment/TLS, distributed rate limiting and real-world ML validation remain outside the verified scope.

---

## 1. Test summary

| Check | Command | Result |
| --- | --- | --- |
| Backend full suite — Phase 1 | `python -m pytest app/tests -o addopts="" -q` | **100 passed in 89.37s** |
| Backend targeted Phase 1 security set | `python -m pytest app/tests/test_config.py app/tests/test_auth.py app/tests/test_security.py app/tests/test_privileged.py app/tests/test_counsellor_notes.py -o addopts="" -q` | **55 passed in 73.38s** |
| Frontend unit tests — Phase 1 | `npm test -- --run` | **14 passed** across 4 files |
| Production build — Phase 1 | `npm run build` | **Succeeded** (3094 modules transformed, built in 15.05s) |
| Backend full suite — final demo audit | `python -m pytest app/tests -o addopts="" -q` | **86 passed in 316.54s** |
| Frontend unit tests — final demo audit | `npm test` | **13 passed** across 4 files |
| Production build — final demo audit | `npm run build` | **Succeeded** (3094 modules transformed, built in 37.84s) |
| Targeted regression set after bug fixes | `python -m pytest app/tests/test_ml_engine.py app/tests/test_recommendation_rules.py app/tests/test_learning.py app/tests/test_seed_careers.py app/tests/test_admin_catalogue.py -o addopts="" -q` | **27 passed** |
| Role matrix subset | `python -m pytest app/tests/test_privileged.py app/tests/test_admin_catalogue.py app/tests/test_counsellor_notes.py app/tests/test_student.py app/tests/test_recommendations.py -o addopts="" -q` | **28 passed in 162.44s** |
| Migration head | `python -m flask --app wsgi.py db heads` | `9c4d7e2a1f60 (head)` |
| Demo database integrity | SQLite schema inspection + `PRAGMA foreign_key_check` | Head revision reached; no foreign-key violations |
| Local Windows startup | Flask `127.0.0.1:5000` + Vite `127.0.0.1:5173` | API health HTTP 200; SPA HTTP 200; Vite `/api` proxy HTTP 200 |

### Phase 1 security verification

- Production validation rejects missing/short `SECRET_KEY`, missing `DATABASE_URL`, empty or wildcard `TRUSTED_HOSTS`, disabled HTTPS/HSTS, insecure cookies, development conveniences, and wildcard CORS.
- `get_config()` no longer silently defaults to development; an unknown environment is rejected.
- WSGI import uses a WSGI server; the built-in Flask runner requires explicit `PF_DEV_SERVER=1` and binds only to `127.0.0.1`.
- Security headers and the 1 MiB request-body limit are covered by tests, including a JSON 413 response.
- CSRF rotation at login, account-status session invalidation, revoked-assignment note blocking, POST-only reset-token verification, and reduced `verify-email` disclosure are covered by regression tests.
- Error handlers no longer log raw database exception text or return raw exception details in HTTP responses.

---

## 2. Requirement-by-requirement verification

| Requirement | Status | Evidence |
| --- | --- | --- |
| Student registration, verification, questionnaire, profile | Pass | Backend auth/student tests and role matrix. |
| Student recommendations, explanations, saved items, feedback | Pass | Recommendation tests verify ranking, reasons, weights, fallback labelling and consent. |
| Skill-gap analysis | Pass | Tests verify weighted coverage (`core=3`, `important=2`, `helpful=1`), priorities and persistence. |
| Personalised roadmap generation | Pass | Tests verify staged tasks, idempotency, progress preservation and reinforcement tasks for reported core/important skills. |
| Admin account/status/counsellor/assignment management | Pass | Admin and privileged tests cover RBAC and assignment flows. |
| Admin catalogue CRUD | Pass | Admin catalogue tests verify persisted DB state, validation, verification rules and in-use deletion protection. |
| Counsellor assignment-gated review and notes | Pass | Counsellor tests verify isolation, version conflicts, fresh retries and validation. |
| Frontend–backend integration | Pass | Axios/CSRF client tests, full API suite, production build and live Vite proxy check. |
| Database relationships and operations | Pass | ORM relationships, migrations, cascade rules, constraints and FK integrity checks. |
| Real ML model, training pipeline and predictions | Pass | Artefact inspection, training metadata, deterministic dataset generator, shared features and `predict_proba()` path. |
| No fake AI/hardcoded recommendations | Pass | Code audit found no mock prediction layer; only indicative catalogue/reference content is fixed. |
| Documentation and diagrams | Pass | `docs/` contains structure, ER, architecture, use-case, data-flow, ML workflow and this report. |

---

## 3. Detailed checks

### 3.1 Backend and API

The full pytest suite exercises the real Flask application with an in-memory SQLite database and CSRF-aware test client. It covers:

- auth: registration, OTP, login, logout, reset tokens, rate limits, session version invalidation;
- student: questionnaire persistence, profile updates, summary, account deletion cascade;
- recommendations: rule score, hybrid score, model fallback, explanation wording, feedback consent;
- skill gap and roadmaps: weighted coverage, task generation, status updates, idempotency;
- admin: catalogue CRUD, validation, assignments, activity and RBAC;
- counsellor: assignment gating, note concurrency, roadmap review;
- configuration: production cookies, HTTPS redirect, HSTS, trusted hosts and ProxyFix opt-in.

### 3.2 Frontend

`npm test` passed 13 tests across four files:

- validation helpers
- note-validation helpers
- feedback-consent helpers
- axios/CSRF client behaviour

`npm run build` succeeded. Largest generated chunk was `charts` at 386.87 kB raw / 104.55 kB gzip, below Vite's default warning threshold. Production sourcemaps are disabled.

### 3.3 Database

- Migration chain: `2d2837326b6a -> 974bb633b3b1 -> b8f1c2d3a4e5 -> 9c4d7e2a1f60`.
- Upgrade/downgrade/upgrade on a copy passed during the security audit.
- Checked-in demo DB was backed up, upgraded to head, and verified:
  - `users.session_version` present
  - `guidance_notes.version` present
  - `rate_limit_counters` present
  - `users.consent_feedback` absent
  - `PRAGMA foreign_key_check` empty
- Routine reseeding now preserves admin catalogue edits; `--force` is the explicit reset.

### 3.4 Machine learning

Verified from the persisted artefact and training metadata:

| Property | Value |
| --- | --- |
| Artefact | `career_model.joblib` loads successfully |
| Estimator wrapper | `CalibratedClassifierCV` |
| Base estimator | `LogisticRegression` |
| Artefact version | `1.0.0` |
| Classes | 21 career slugs |
| Dataset | 630 curated synthetic rows |
| Vectorised features | 61 |
| Sample probability sum | 1.0 |
| Selected in CV | LogisticRegression, weighted F1 0.9437 |

The recorded holdout metrics are in `backend/app/ml/models/evaluation.json` and are reproduced in [ML_WORKFLOW.md](ML_WORKFLOW.md). They apply only to the curated synthetic distribution.

### 3.5 Windows local startup

The following behaviour was verified with the demo database on Windows:

```text
GET http://127.0.0.1:5000/api/health
  -> 200 {"environment":"development","service":"AI Career Path API","status":"ok","version":"1.0.0"}

GET http://127.0.0.1:5173/
  -> 200, React root element present

GET http://127.0.0.1:5173/api/health
  -> 200, same API health JSON through the Vite proxy
```

The Flask development server is suitable for demonstration only. The production build was verified separately with `npm run build`.

---

## 4. Bugs fixed during final audit

| Area | Fix |
| --- | --- |
| Admin catalogue | Added validated editing for related interests, strengths and career opportunities used in scoring. |
| Account deletion | Logout call is now best-effort so the post-deletion redirect is not blocked by a 401. |
| Admin dashboard | Server-side student search/pagination, debounced reload, null counsellor-profile guards. |
| Counsellor notes | Task-level notes are now displayed to students. |
| Model status | Dataset object is formatted before rendering, preventing a React crash. |
| ML honesty | Empty/usable probability output now controls `ml_available`; each recommendation records the scoring mode actually used. |
| Rule matching | Compound pathway categories such as `Professional / Design` are recognised as practical where appropriate. |
| Roadmaps | Reported core/important skills now receive reinforcement tasks. |
| Seeding | Routine reseed no longer overwrites admin catalogue edits. |
| Roadmap UI | Action label is now **Generate roadmap**; dashboard counts only active roadmaps. |
| Demo DB | Upgraded to migration head; no stale recommendation explanations remain. |

---

## 5. Remaining limitations

1. Deployment TLS/proxy/host configuration is documented but not certified in a real environment.
2. Rate limiting is per-process and SQLite-backed; a reverse proxy/WAF is needed for distributed enforcement.
3. The ML dataset is curated and synthetic; probabilities are not real-world admission, placement or success probabilities.
4. Budget, location and relocation answers are stored but not scored by the current recommendation engine.
5. Skill proficiency is displayed but coverage currently treats any reported skill as present.
6. All seeded careers use `All India` applicability, so state does not currently differentiate rankings.
7. Feedback is stored for review and does not automatically retrain the model.
8. Frontend tests cover utilities and the HTTP/CSRF client; there are no component-level UI tests.
9. The loaded ML artefact is cached per process; restart Flask after retraining with the same artefact version.
10. SQLite and the Flask development server are appropriate for a local college demo, not multi-user production deployment.

---

## 6. Final verdict

The application is functional and demonstrable for the requested college mini-project scope. Recommended demo flow: student registration/questionnaire → recommendations → skill gap → roadmap → admin catalogue/assignment → counsellor notes. Do not present the ML scores as real-world predictions or describe the build as production-ready.
