# System architecture

## Runtime view

```mermaid
flowchart TB
    subgraph Browser["Browser"]
        UI["React 19 SPA\n(Vite dev server or static dist)"]
    end

    subgraph Dev["Local development"]
        VITE["Vite dev server :5173\n/api proxy -> 127.0.0.1:5000"]
    end

    subgraph API["Flask application :5000"]
        MW["Middleware\nHTTPS redirect (prod), trusted hosts,\nCSRF, session-version check, CORS"]
        ROUTES["Blueprints\n/auth /student /careers /recommendations\n/skill-gap /roadmaps /admin /counsellor /health"]
        GUARDS["RBAC decorators\nstudent | admin | counsellor\n+ counsellor assignment gate"]
        SVC["Domain services\nprofile, catalogue, recommendation,\nskill-gap, roadmap, auth, rate limit"]
    end

    subgraph Data["Persistence"]
        DB[("SQLite\ncareer_path.db")]
        ART[("ML artefact\ncareer_model.joblib\nevaluation.json")]
    end

    UI --> VITE
    VITE -->|same-origin /api| MW
    UI -->|production static build| MW
    MW --> ROUTES --> GUARDS --> SVC
    SVC --> DB
    SVC --> ART
```

## Layer responsibilities

| Layer | Responsibility |
| --- | --- |
| React SPA | Renders role-specific dashboards, collects questionnaire/feedback/notes, owns client validation and token forwarding. |
| Vite | Serves the SPA in development and proxies `/api` so the session cookie remains same-origin. `npm run build` emits static assets. |
| Flask middleware | Enforces trusted hosts, optional HTTPS redirect/HSTS, CSRF on authenticated mutations, and session invalidation after credential changes. |
| Blueprints | Thin HTTP layer: parse JSON, enforce authentication/role guards, call services, return a consistent JSON error envelope. |
| Services | All business rules: questionnaire validation, catalogue CRUD, rule scoring, hybrid ranking, weighted gap analysis, roadmap generation, note concurrency, token hashing and rate limiting. |
| SQLAlchemy models | ORM entities, relationships, constraints and cascade behaviour. |
| ML package | Deterministic synthetic dataset, shared feature encoding, model training/calibration, lazy inference. |
| SQLite | Local demo persistence with enforced foreign keys. A production deployment should use a managed database. |

## Request/security flow

```mermaid
sequenceDiagram
    participant U as Browser
    participant V as Vite/Static
    participant F as Flask middleware
    participant B as Blueprint + guards
    participant S as Service
    participant D as SQLite / ML artefact

    U->>V: SPA action
    V->>F: /api request with session cookie
    F->>F: host/TLS/CSRF/session-version checks
    F->>B: dispatch
    B->>B: login_required + roles_required (+ assignment for counsellor)
    B->>S: validated payload
    S->>D: read/write through ORM or predict_proba()
    D-->>S: rows / probabilities
    S-->>B: domain result
    B-->>U: JSON envelope
```

## Role boundaries

- **Student** routes under `/api/student`, `/api/recommendations`, `/api/skill-gap`, `/api/roadmaps`.
- **Admin** routes under `/api/admin`; includes catalogue CRUD and assignment management.
- **Counsellor** routes under `/api/counsellor`; every student-specific call is additionally checked against active assignments.
- Public routes under `/api/auth` and `/api/careers` are read-only or rate-limited authentication flows.

## Deployment note

This architecture is demonstrated locally with the Flask development server and Vite. Production operation would additionally require a verified TLS-terminating reverse proxy, a real WSGI server, configured `TRUSTED_HOSTS`, a managed database, distributed rate limiting and SMTP. Those controls are described but not certified by this demonstration.
