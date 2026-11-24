# Project folder structure

This document describes the checked-in source tree. Generated cache and build directories (`__pycache__`, `.pytest_cache`, `node_modules`, `dist`, `.venv`) are omitted.

```text
AI CAREER PATH/
├─ README.md                         Main setup, demo and API guide
├─ SECURITY_AUDIT.md                 Security controls and residual risks
├─ docs/                             Demonstration diagrams and workflow notes
│  ├─ PROJECT_STRUCTURE.md           This file
│  ├─ DATABASE_ER_DIAGRAM.md         Entity-relationship diagram and key constraints
│  ├─ SYSTEM_ARCHITECTURE.md         Frontend/backend/ML/database architecture
│  ├─ USE_CASE_DIAGRAM.md            Actor and use-case map
│  ├─ DATA_FLOW_DIAGRAM.md           Data flows across the main journeys
│  ├─ ML_WORKFLOW.md                 Dataset, training, calibration and inference
│  └─ TESTING_REPORT.md              Final verification results and limitations
│
├─ backend/
│  ├─ wsgi.py                        Flask development/WSGI entry point
│  ├─ requirements.txt               Pinned Python dependencies
│  ├─ pytest.ini                     Backend test configuration
│  ├─ .env.example                   Safe development defaults and deployment variables
│  ├─ app/
│  │  ├─ __init__.py                 App factory, sessions, CSRF, HTTPS/RBAC hooks
│  │  ├─ config.py                   Development/testing/production configuration
│  │  ├─ extensions.py               SQLAlchemy, Flask-Login, CORS, Mail, Migrate
│  │  ├─ api/                        HTTP blueprints
│  │  │  ├─ auth.py                  Registration, OTP, login, reset, logout, session
│  │  │  ├─ student.py               Profile, questionnaire, summary, account deletion
│  │  │  ├─ careers.py               Public career catalogue reads
│  │  │  ├─ recommendations.py       Generation, save, feedback, model status
│  │  │  ├─ skill_gap.py             Weighted skill-gap reports
│  │  │  ├─ roadmaps.py              Roadmap creation, status and task progress
│  │  │  ├─ admin.py                 Users, assignments, activity, catalogue endpoints
│  │  │  ├─ counsellor.py            Assignment-gated students, notes and reviews
│  │  │  ├─ health.py                Health check
│  │  │  └─ decorators.py            login_required / roles_required wrappers
│  │  ├─ data/options.py             Questionnaire options and indicative reference links
│  │  ├─ ml/
│  │  │  ├─ dataset.py               Deterministic curated synthetic dataset generator
│  │  │  ├─ features.py              Shared training/inference feature encoding
│  │  │  ├─ train.py                 Candidate comparison, CV, calibration, metrics
│  │  │  ├─ predict.py               Lazy artefact loading and probability inference
│  │  │  └─ models/                  Generated joblib artefact and evaluation.json
│  │  ├─ models/                     SQLAlchemy ORM entities and association tables
│  │  ├─ services/
│  │  │  ├─ auth_service.py          Password/OTP/token logic and activity logging
│  │  │  ├─ profile_service.py       Questionnaire persistence and validation
│  │  │  ├─ catalogue_service.py     Validated admin catalogue CRUD
│  │  │  ├─ reference_service.py     Reference-list seeding
│  │  │  ├─ rate_limit_service.py    SQLite fixed-window limiter
│  │  │  ├─ recommendation/          Rule scoring and hybrid ranking engine
│  │  │  ├─ skill_gap_service.py     Weighted coverage and priorities
│  │  │  └─ roadmap_service.py       Staged roadmap and task generation
│  │  ├─ seeds/                      Indicative catalogue data and idempotent seeder
│  │  ├─ tests/                      Backend/API/ML/security pytest suite
│  │  └─ utils/                      CSRF, validators and error envelope
│  ├─ migrations/                    Alembic/Flask-Migrate revisions
│  ├─ scripts/
│  │  ├─ init_db.py                  Create all tables
│  │  ├─ seed_data.py                Seed catalogue; `--force` explicitly resets edits
│  │  ├─ train_model.py              Retrain the real model artefact
│  │  └─ create_admin.py             Secure interactive admin/counsellor bootstrap
│  └─ instance/career_path.db        SQLite demo database (catalogue seeded, schema at head)
│
└─ frontend/
   ├─ package.json                   Vite/React scripts and dependencies
   ├─ vite.config.js                 Dev server and `/api` proxy configuration
   ├─ index.html                     SPA shell with `no-referrer` policy
   └─ src/
      ├─ main.jsx                    React root
      ├─ App.jsx                     Routes and role-protected shell
      ├─ api/                        Axios clients grouped by domain + client tests
      ├─ components/                 Layout, routing and reusable UI primitives
      ├─ context/AuthContext.jsx     Session state and auth actions
      ├─ pages/
      │  ├─ auth/                    Register, verify, login, forgot/reset password
      │  ├─ student/                 Dashboard, questionnaire, careers, recommendations,
      │  │                           skill gap, roadmaps, profile
      │  ├─ admin/                   Admin dashboard and catalogue manager
      │  ├─ counsellor/              Assignment-gated counsellor workspace
      │  └─ Landing.jsx, NotFound.jsx
      └─ utils/                      Validation, password, feedback and note helpers
```

## Important generated/runtime files

| Path | Purpose | Committed? |
| --- | --- | --- |
| `backend/instance/career_path.db` | Local SQLite demo database | Yes, for a working demo; it is not a production database |
| `backend/app/ml/models/career_model.joblib` | Trained calibrated classifier artefact | Yes, for demonstration |
| `backend/app/ml/models/evaluation.json` | Actual training/evaluation metadata and caveat | Yes |
| `backend/.env` | Local secrets and SMTP settings | No |
| `backend/.venv/`, `frontend/node_modules/` | Dependencies | No |
| `frontend/dist/` | Production build output | No |
