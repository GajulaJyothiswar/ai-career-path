# PathFinderAI — AI Career Guidance After Class 10

PathFinderAI is a full-stack demonstration platform that helps Indian students explore pathways after Class 10 (PUC, diploma, ITI, vocational and professional routes). It combines a transparent rule engine with an evaluated, calibrated scikit-learn classifier, then explains every recommendation in plain language.

> **Important honesty note:** catalogue records are labelled **indicative** or **verified**; even verified entries require you to confirm current rules with the institution. The ML model is trained on **curated synthetic profiles derived from documented career archetypes**, not on real student outcomes. Scores are guidance signals, not admissions, placement or success probabilities. Feedback is stored for future review and **does not automatically retrain** the model.

---

## 1. What is included

| Layer | Technology | What it does |
| --- | --- | --- |
| Frontend | React 19, Vite, Tailwind CSS, Framer Motion, Recharts, Lucide icons | Registration, email verification, six-step questionnaire, career browser, recommendation cards, skill-gap charts, roadmaps, and role-specific dashboards. |
| Backend | Flask, Flask-Login, Flask-CORS, Flask-SQLAlchemy, Flask-Migrate | REST API, cookie-based sessions, RBAC, hashed passwords/OTPs/tokens, activity logs, and all domain services. |
| Database | SQLite via SQLAlchemy | 25 SQLAlchemy models (plus association tables) covering users, profiles, careers, recommendations, gaps, roadmaps, feedback, assignments, notes, rate-limit counters and audit logs. SQLite foreign keys are enforced on every connection. |
| AI/ML | scikit-learn, pandas, numpy | Documented synthetic dataset generator, model comparison, 5-fold CV selection, sigmoid calibration, and hybrid ranking. |
| Tests | pytest, Vitest | 86 backend tests (ML/services, catalogue CRUD, security, RBAC and API flows) and 13 frontend tests (utilities, CSRF client behavior). |

### Roles

- **Student** — public registration, questionnaire, recommendations, skill-gap analysis, roadmaps, consented feedback, account deletion.
- **Admin** — account status control, counsellor creation, student/counsellor assignments, validated catalogue CRUD (pathways, careers, courses, skills, resources, eligibility and required skills), and activity review.
- **Counsellor** — sees **only assigned students**, reviews profiles/recommendations/gaps/roadmaps, and records versioned guidance notes with conflict-safe edit/delete.

Public registration can only create a `student` account. Admin and counsellor accounts are created with the secure CLI (or by an authenticated admin for counsellors); there are no hardcoded default credentials.

---

## 2. Project structure

A detailed annotated tree is in [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md). Diagram and workflow links are listed in [Section 11](#11-final-demo-setup-vs-code-windows).

```text
AI CAREER PATH/
├─ backend/
│  ├─ app/
│  │  ├─ api/                 # auth, student, careers, recommendations, skill-gap,
│  │  │                      # roadmaps, admin, counsellor, health
│  │  ├─ data/                # questionnaire options and official reference links
│  │  ├─ ml/
│  │  │  ├─ dataset.py        # curated synthetic profile generator
│  │  │  ├─ train.py          # model comparison, calibration, evaluation report
│  │  │  ├─ predict.py        # lazy model loading and probability inference
│  │  │  ├─ features.py       # shared feature encoding
│  │  │  └─ models/           # generated artefacts (joblib ignored by git)
│  │  ├─ models/              # SQLAlchemy models
│  │  ├─ seeds/               # indicative catalogue + idempotent seeder
│  │  ├─ services/            # auth, profile, recommendation, skill-gap, roadmap logic
│  │  ├─ tests/               # pytest suite
│  │  ├─ config.py            # environment-driven configuration
│  │  └─ __init__.py          # app factory
│  ├─ migrations/             # Flask-Migrate revisions
│  ├─ scripts/                # init_db, seed_data, train_model, create_admin
│  ├─ .env.example
│  └─ requirements.txt
├─ frontend/
│  ├─ src/api/                # axios clients grouped by domain
│  ├─ src/components/         # layout, routing and reusable UI
│  ├─ src/context/            # AuthContext
│  ├─ src/pages/              # auth, student, admin, counsellor pages
│  └─ src/utils/              # validation helpers and tests
├─ .gitignore
└─ README.md
```

---

## 3. Windows setup

### 3.1 Prerequisites

- Python 3.11+ (Python 3.14 was used during development)
- Node.js 20+ and npm
- PowerShell

Verify:

```powershell
python --version
node --version
npm --version
```

### 3.2 Backend

Run all commands from the project root unless stated otherwise.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

> If PowerShell blocks the virtualenv activation script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, then activate again. If `pip.exe` is blocked in your environment, always use `python -m pip`.

Copy the example environment file:

```powershell
copy .env.example .env
```

The supplied `.env.example` deliberately uses safe defaults:

- random per-process `SECRET_KEY` in development (no secret stored in source)
- SQLite at `backend/instance/career_path.db`
- `DEV_OTP_TO_CONSOLE=false`: no OTP/reset token is printed or returned in JSON by default
- no SMTP configured, so real email delivery requires you to add SMTP settings

For a no-SMTP local demo, set `DEV_OTP_TO_CONSOLE=true` in `backend/.env` **in development only**; the OTP/reset token is then printed to the Flask console and returned as `dev_otp`/`dev_token` in the JSON response. Production forces this flag off even if it is set in the environment.

The application now fails closed: `FLASK_ENV` must be set explicitly, `get_config()` defaults to `production` when it is absent, and an unknown environment is rejected. Local setup uses the copied `.env` (`FLASK_ENV=development`).

For production, set a strong `SECRET_KEY` (at least 32 characters), an explicit `DATABASE_URL`, configure SMTP, set `FLASK_ENV=production`, terminate HTTPS at a trusted reverse proxy, and set `TRUSTED_HOSTS` to your public host(s). Wildcard hosts are rejected. Production forces secure session/remember/CSRF cookies, an HTTP-to-HTTPS 308 redirect, HSTS, and a 1 MiB request-body limit. Enable `TRUST_PROXY_HEADERS=true` **only** behind a trusted proxy that overwrites (not appends) `X-Forwarded-*` headers; otherwise leave it off. Serve the app with a WSGI server such as `gunicorn wsgi:app`; the Flask development runner requires `PF_DEV_SERVER=1` and binds only to `127.0.0.1`. See `backend/.env.example` for deployment variables. For PostgreSQL driver setup on Windows and AWS Linux, see `docs/POSTGRESQL_DRIVER_SETUP.md`. For the controlled staging PostgreSQL configuration and rollback procedure, see `docs/STAGING_VERIFICATION_REPORT.md`.

Initialise the database, seed the catalogue and train/verify the model:

```powershell
python -m scripts.init_db
python -m scripts.seed_data
python -m scripts.train_model
python -m pytest
```

Expected seed counts: `pathways: 17`, `careers: 21`, `courses: 44`, `resources: 14`.

If you are upgrading an existing development database after a schema change, use Flask-Migrate instead of `init_db`:

```powershell
python -m flask --app wsgi.py db upgrade
```

Start the API:

```powershell
python wsgi.py
```

Flask runs on `http://127.0.0.1:5000`.

### 3.3 Create privileged accounts

Create the first admin from the CLI. Passwords are entered interactively and never passed as command-line arguments.

```powershell
python -m scripts.create_admin --role admin
python -m scripts.create_admin --role counsellor
```

You will be prompted for a full name, email and password. Counsellors can also be created later from the admin dashboard.

### 3.4 Frontend

In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to Flask, so the browser sees a single origin and the httpOnly session cookie works without extra CORS configuration.

---

## 4. Demo walkthrough

1. **Register a student.** Open `/register`, enter a name, email and strong password, accept the data-consent checkbox. With SMTP configured, use the emailed OTP; for a local no-SMTP demo, enable `DEV_OTP_TO_CONSOLE=true` and use the 6-digit OTP shown in the Flask console or development JSON response.
2. **Complete the questionnaire.** Six short steps: personal details, academics, interests, strengths, existing skills, preferences. Only the Class 10 total percentage is required — the other sections are optional, and there is no marksheet upload.
3. **Explore careers.** Browse the labelled catalogue (`indicative` or admin-reviewed `verified`), filter by category, and open a career to see its route, verification note, source reference, skills and resources.
4. **Generate recommendations.** Open **Recommendations** and click **Generate recommendations**. The UI shows:
   - a compatibility score (0–100),
   - the transparent rule score,
   - the calibrated ML score and probability when the model artefact is available,
   - the exact rule/model weights used,
   - human-readable reasons and indicative qualifications.
5. **Save and give feedback.** Bookmark a recommendation and optionally submit feedback. Feedback requires an explicit consent checkbox and is stored for future review only.
6. **Analyse a skill gap.** Pick a career and compare your self-reported skills against its required skills. Coverage is weighted: `core = 3`, `important = 2`, `helpful = 1`.
7. **Build a roadmap.** From a recommendation, choose **Generate roadmap**. The staged plan is created once; mark tasks pending/in progress/completed/skipped and track progress. Regeneration preserves existing tasks, status and counsellor notes.
8. **Admin view.** Log out, log in as the CLI-created admin, and open `/admin/dashboard`. Review stats, students, counsellors, assignments, catalogue records and activity. Change a career's verification status only after reviewing an authoritative source.
9. **Counsellor view.** Assign a counsellor to the student from the admin dashboard, then log in as that counsellor. Only assigned students appear. Add guidance notes, review a roadmap, and leave task-level notes; those notes are visible on the student's roadmap page.

Password reset is also demoable at `/forgot-password`. The reset token is never placed in a URL: the emailed instructions tell the user to paste the one-time token into `/reset-password`. In development, a **Continue** button can pass the returned token through React router state when `DEV_OTP_TO_CONSOLE=true`; legacy `?token=` links are scrubbed from the address bar and the app sends a global `no-referrer` policy. With SMTP unconfigured, the token is printed to the console and returned in JSON only in development; production forces that convenience off.

---

## 5. REST API summary

All endpoints are prefixed with `/api`. Session authentication uses a cookie; send `credentials` (the frontend axios client already does). Authenticated mutations also require the `X-CSRF-Token` header. The SPA fetches the token from `GET /api/auth/csrf` and automatically adds it to `POST`, `PUT`, `PATCH` and `DELETE` requests. Public authentication endpoints are exempt from CSRF and are rate limited instead.

### Public

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Health check |
| GET | `/auth/csrf` | CSRF token for the current session |
| POST | `/auth/register` | Student-only registration (rate limited) |
| POST | `/auth/verify-email` | Verify OTP |
| POST | `/auth/resend-otp` | Request a fresh OTP (rate limited) |
| POST | `/auth/login` | Login (rate limited) |
| GET | `/auth/me` | Current user (authenticated session required) |
| POST | `/auth/forgot-password` | Request reset token (rate limited) |
| POST | `/auth/verify-reset-token` | Validate reset token from a JSON body (rate limited) |
| POST | `/auth/reset-password` | Set a new password (rate limited) |
| GET | `/careers` | Paginated catalogue with search/category filters |
| GET | `/careers/<slug>` | Career details |
| GET | `/careers/pathways` | Education pathways |
| GET | `/careers/skills` | Skill list |

Catalogue responses include `verification_status`, `verification_label` and `verification_note`. An admin must supply a source reference before a record can be marked `verified`.

### Student (role `student`)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET/PATCH | `/student/profile` | Read/update profile |
| GET | `/student/options` | Questionnaire option lists |
| POST | `/student/questionnaire` | Save all six sections |
| PUT | `/student/interests`, `/strengths`, `/skills` | Granular updates |
| PATCH | `/student/preferences` | Preference updates |
| GET | `/student/summary`, `/student/activity` | Dashboard data |
| DELETE | `/student/account` | Password-confirmed account deletion |
| GET | `/recommendations/model-status` | Real model/evaluation metadata |
| POST | `/recommendations/generate` | Generate and persist ranked recommendations |
| GET | `/recommendations` | Saved/recent recommendations |
| PATCH | `/recommendations/<id>/save` | Bookmark toggle |
| POST | `/recommendations/<id>/feedback` | Consent-gated feedback |
| POST | `/skill-gap/generate` | Weighted skill-gap analysis |
| GET | `/skill-gap`, `/skill-gap/<id>` | Gap history |
| POST | `/roadmaps/generate` | Idempotent roadmap generation |
| GET | `/roadmaps`, `/roadmaps/<id>` | Roadmaps |
| PATCH | `/roadmaps/<id>` | Roadmap status |
| PATCH | `/roadmaps/<id>/tasks/<taskId>` | Task progress |

### Admin (role `admin`)

`GET /admin/overview`, `GET /admin/students`, `GET /admin/students/<id>`, `PATCH /admin/users/<id>/status`, `GET/POST /admin/counsellors`, `POST /admin/assignments`, `DELETE /admin/assignments/<id>`, `GET /admin/activity`.

Catalogue management (`CatalogueManager.jsx`): `GET /admin/catalogue/options`, `GET/POST /admin/careers`, `PATCH /admin/careers/<id>`, `PATCH /admin/careers/<id>/eligibility`, `GET/PUT /admin/careers/<id>/required-skills`, `DELETE /admin/careers/<id>`, and validated `GET/POST/PATCH/DELETE` collections for `/admin/pathways`, `/admin/courses`, `/admin/skills`, and `/admin/learning-resources`. The career editor also manages `related_interests`, `related_strengths` and `career_opportunities`, which directly affect rule scoring. Deleting a career with student history is blocked; deactivate it instead. A routine `python -m scripts.seed_data` never overwrites those admin edits; `--force` is the explicit reset.

### Counsellor (role `counsellor`)

`GET /counsellor/overview`, `GET /counsellor/students`, `GET /counsellor/students/<id>`, `POST /counsellor/students/<id>/notes`, `PATCH/DELETE /counsellor/notes/<id>` (accept `expected_version`; stale writes return 409 `note_version_conflict`), `PATCH /counsellor/roadmaps/<id>`, `PATCH /counsellor/roadmaps/<id>/tasks/<taskId>`.

All role-restricted endpoints return `401` when unauthenticated and `403` for the wrong role. Counsellor student lookups return `404` when the student is not assigned to that counsellor.

---

## 6. Recommendation methodology

### Transparent rules

The rule engine compares questionnaire answers with each career's indicative interests, strengths and required skills. It produces a 0–100 score and concrete reasons such as shared interests, matching strengths, reported skills, learning preference and broad state applicability. Every reason is stored with the recommendation. Budget, preferred study location and relocation answers are collected for the counsellor review flow but are not currently scored.

### Model

- Dataset: **21 career archetypes × 30 controlled variations = 630 labelled rows**, 61 sparse features.
- Features: interest flags, strength flags, skill flags, normalised Class 10 percentage, and learning-preference flag — the same encoding is used for training and inference.
- Model selection: 5-fold CV weighted F1 on the training split. Candidates included Decision Tree, Random Forest, KNN, Logistic Regression and Naive Bayes.
- Selected model: **LogisticRegression** (CV weighted F1 `0.9437`).
- Uncalibrated holdout: accuracy `0.9603`, weighted F1 `0.9577`.
- Calibration: sigmoid/Platt scaling fitted on the training split only. The calibration step trades a little raw accuracy for better probability quality: calibrated holdout accuracy `0.9524`, weighted F1 `0.9365`, Brier score `0.0075`, log loss `0.4291`.
- Live `ml_probability` uses the calibrated estimator. Metadata and caveats are available at `/api/recommendations/model-status` and in `backend/app/ml/models/evaluation.json`.

### Hybrid score

When the model artefact is available:

```text
compatibility_score = 0.65 × rule_score + 0.35 × (calibrated_probability × 100)
```

Otherwise the engine is explicitly `rules-only-v1`. The UI and API label the blended value as `compatibility_score`, never as a probability. `ml_probability` is exposed separately and described as calibrated only with respect to the curated training distribution.

Retrain at any time:

```powershell
cd backend
python -m scripts.train_model
```

If `career_model.joblib` is missing, the app still works in rules-only mode.

---

## 7. Security and privacy

- Passwords are hashed with Werkzeug PBKDF2-SHA256 (600,000 iterations).
- Verification OTPs and password-reset tokens are stored **hashed**, with expiry, attempt limits and resend cooldown.
- Password reset uses a 256-bit URL-safe token, stores only its SHA-256 hash, expires it, permits a single use, invalidates older tokens when a new one is requested, and revokes all outstanding tokens and login sessions after a successful reset. The token is pasted into the reset form, never carried in a URL; legacy query tokens are scrubbed and the app sends `no-referrer`.
- Sessions are httpOnly cookies with `SameSite=Lax`; `Secure` is configurable and forced in production. A `session_version` check invalidates older sessions after a credential change.
- CSRF protection requires an `X-CSRF-Token` header on authenticated state-changing requests. The server keeps the token in the signed session and mirrors it into a readable cookie only so the SPA can copy it into the header.
- Sensitive public endpoints are rate limited in the application with SQLite fixed-window counters and return `Retry-After` on HTTP 429: login (email + IP), registration (IP), OTP verification/resend (IP + email), password-reset request (IP + email) and reset-token checks/reset (IP).
- RBAC decorators protect every privileged endpoint; counsellor access is additionally assignment-gated.
- No SMTP credentials or API keys are committed. Copy `.env.example` to `.env` and keep `.env` out of version control.
- Development convenience values (`dev_otp`, `dev_token`) are returned only when `DEV_OTP_TO_CONSOLE=true`; production forces the flag off.
- Feedback requires explicit per-submission consent. Account deletion requires the password; enforced foreign keys remove the profile, recommendations, skill-gap reports, roadmaps, tasks and feedback, while audit logs are retained with `user_id=NULL`.
- Catalogue records are `indicative` by default; changing them to `verified` is an explicit admin action that requires a source reference.
- Production forces secure cookies, HTTPS redirect and HSTS; `TRUSTED_HOSTS` uses Flask 3 host validation and ProxyFix is opt-in.
- Guidance notes use optimistic concurrency (`expected_version`), so stale edits/deletes return 409 instead of overwriting another counsellor's change.

This is still a demonstration application. TLS/proxy configuration must be verified in the real deployment, and the application-level limiter is per process and SQLite-backed, so a reverse proxy/WAF should also enforce distributed rate limiting. A formal privacy review and a real verified careers dataset are still needed; the ML evaluation is based on curated synthetic profiles only. See the remaining-risk list in [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

---

## 8. Tests

```powershell
cd backend
python -m pytest app/tests -o addopts="" -q
python -m flask --app wsgi.py db heads
```

```powershell
cd frontend
npm test
npm run build
```

Verified on 2026-11-24: the final demo audit passed **86 backend tests in 316.54s**, **13 frontend tests** and a production build; after Phase 1 hardening, the full backend suite passes **100 tests in 89.37s**, the frontend passes **14 tests**, and the production build succeeds in **15.05s**. The suite includes dedicated ML/service tests, admin-catalogue tests, counsellor-note concurrency tests, security/reset-token tests, deployment-config tests, seed-safety/rule-edge-case tests, and the student/admin/counsellor role matrix. `vite.config.js` splits the bundle into React, router, HTTP, motion and chart chunks, so no single bundle exceeds Vite's default warning threshold. Production sourcemaps are disabled to keep the build fast. See [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) for command-level results and [docs/PHASE_1_REPORT.md](docs/PHASE_1_REPORT.md) for the Phase 1 scope and verification record.

Migration and integrity checks:

- `python -m flask --app wsgi.py db heads` reports a single head: **`9c4d7e2a1f60`**.
- On a copy of the existing SQLite database, `974bb633b3b1 -> b8f1c2d3a4e5 -> 9c4d7e2a1f60` upgraded cleanly, downgraded to `b8f1c2d3a4e5`, and upgraded again. Final state: `users.session_version` and `guidance_notes.version` present, `users.consent_feedback` absent, `PRAGMA foreign_key_check` returned `[]`.
- `PRAGMA foreign_keys` is `1` on application connections. For any existing local SQLite database, run `python -m flask --app wsgi.py db upgrade` before using it with the current schema. During the 2026-11-24 final audit, the local demo database was upgraded to head `9c4d7e2a1f60` and `PRAGMA foreign_key_check` returned no violations.

Role checks passed in the final automated rerun (**28 passed in 162.44s**): student questionnaire/recommendations/feedback/skill-gap/roadmaps, admin catalogue CRUD and assignments, and counsellor assignment-gated notes/roadmap review. An earlier live Vite `/api` proxy smoke test also passed the full registration-to-account-deletion flow.

These checks verify the current demonstration build; they are not a production-readiness certification. See the security limitations above before deploying.

---

## 9. Troubleshooting

| Problem | Fix |
| --- | --- |
| OTP not visible | With SMTP configured, check the inbox. For a local no-SMTP demo, set `DEV_OTP_TO_CONSOLE=true` in development, then watch the Flask console or `dev_otp` in the JSON response. |
| Frontend shows network errors | Confirm Flask is running on port 5000 and Vite on 5173; check the proxy in `frontend/vite.config.js`. |
| Model status says unavailable | Run `python -m scripts.train_model` from `backend`. The app still works in rules-only mode. |
| `SECRET_KEY` error on startup | Set `SECRET_KEY` in `backend/.env` for production (or any non-development/testing config). Development and testing generate a per-process key. |
| Empty career catalogue | Run `python -m scripts.seed_data`. Use `--force` to refresh existing records. |
| Counsellor sees no students | An admin must create an active assignment from the admin dashboard. |
| Python dependency install fails on Windows | Use `python -m pip install -r requirements.txt` inside the activated `.venv`; avoid `pip.exe`. |

---

## 10. Limitations

- No marksheet upload or document verification.
- No live admission data, seat matrices, cut-offs or state-specific rules are inferred.
- No real-world success prediction; the ML dataset is curated and synthetic.
- Feedback is stored but not used for automatic training or ranking updates.
- Admin/counsellor bootstrapping is intentionally CLI-based for the first privileged account.
- Budget, preferred study location and relocation answers are stored for counsellor review but are not scored by the rule engine or ML model.
- Self-reported skill proficiency is displayed but coverage currently treats any reported skill as present.
- All seeded careers use `All India` applicability, so state does not currently differentiate recommendations.
- The loaded ML artefact is cached per process; restart Flask after retraining in place with the same artefact version.
- SQLite is appropriate for a local demo; use a managed database for multi-user production deployment.

## 11. Final Demo Setup (VS Code, Windows)

### Documentation artifacts

Prepared for final audit/demonstration:

- [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md)
- [docs/DATABASE_ER_DIAGRAM.md](docs/DATABASE_ER_DIAGRAM.md)
- [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md)
- [docs/USE_CASE_DIAGRAM.md](docs/USE_CASE_DIAGRAM.md)
- [docs/DATA_FLOW_DIAGRAM.md](docs/DATA_FLOW_DIAGRAM.md)
- [docs/ML_WORKFLOW.md](docs/ML_WORKFLOW.md)
- [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md)

### Exact commands to run in VS Code (Windows PowerShell)

Open the project folder `AI CAREER PATH` in VS Code. Use two terminals.

**Terminal 1 - Backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env -ErrorAction SilentlyContinue
# Optional for no-SMTP demo: set DEV_OTP_TO_CONSOLE=true in backend\.env
python -m flask --app wsgi.py db upgrade
python -m scripts.seed_data
python -m scripts.train_model
python wsgi.py
```

Backend runs at `http://127.0.0.1:5000`.

**Terminal 2 - Frontend**

```powershell
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`.

Verified on Windows on 2026-11-24: Flask `GET /api/health` returned HTTP 200, the Vite SPA returned HTTP 200 with the React root element, and `http://localhost:5173/api/health` proxied to Flask with HTTP 200.

### Demo account setup

- **Student:** Register at `http://localhost:5173/register`. For local no-SMTP demo, set `DEV_OTP_TO_CONSOLE=true` in `backend/.env` (development only), then use the OTP shown in Flask console / `dev_otp` response on the verify screen.
- **Admin:** Create from CLI (interactive password, not stored in command args):

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m scripts.create_admin --role admin
```

- **Counsellor:** Create from CLI, or create from Admin dashboard after admin login:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m scripts.create_admin --role counsellor
```

- **Assign counsellor to student:** Login as admin -> Admin Dashboard -> create/select active assignment.

### Pre-demo checks

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest app/tests -o addopts="" -q
cd ..\frontend
npm test
npm run build
```
