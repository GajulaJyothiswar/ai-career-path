# Phase 1 progress report — version control, production configuration and high-priority security

**Date:** 2026-11-24  
**Branch:** `phase/1-security-hardening`  
**Baseline commit:** `95383b3` (`chore: commit pre-phase-1 baseline`)  
**Database impact:** none. No schema change, migration, data deletion, or destructive operation was performed.

## 1. Version control

- The project folder is now its own Git repository instead of being untracked inside the unrelated home-directory repository.
- The complete pre-change application was committed as the baseline before any Phase 1 edits.
- All Phase 1 work is isolated on `phase/1-security-hardening`.
- Existing Alembic migration history is unchanged. `python -m flask --app wsgi.py db heads` still reports the single head `9c4d7e2a1f60 (head)`.

## 2. Changes implemented

### Fail-closed environment configuration

- `get_config()` defaults to `production` when `FLASK_ENV` is absent and raises a clear error for unknown environments; it no longer silently uses development.
- Production validation now requires:
  - `SECRET_KEY` of at least 32 characters;
  - an explicit `DATABASE_URL`;
  - a non-empty `TRUSTED_HOSTS` list with no wildcard entries;
  - `FORCE_HTTPS` and `HSTS_ENABLED`;
  - secure session, remember-me and CSRF cookies;
  - no `DEBUG`, `TESTING` or `DEV_OTP_TO_CONSOLE`;
  - an explicit CORS allowlist without `*`.
- `backend/.env.example` documents `MAX_CONTENT_LENGTH` and the production `DATABASE_URL` requirement.

### Safer WSGI default

- `backend/wsgi.py` exports the WSGI application for servers such as Gunicorn.
- Running it directly now refuses to start unless `PF_DEV_SERVER=1` is set, and the explicit dev server binds only to `127.0.0.1`.

### Trusted host, proxy and transport controls

- Existing Flask 3 `TRUSTED_HOSTS` checking and opt-in `ProxyFix` behaviour are retained and are now backed by production validation.
- All responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` and a restrictive `Content-Security-Policy`.
- Request bodies are limited to 1 MiB by default; oversized bodies return a JSON `413 payload_too_large` response.

### Authentication and session hardening

- `POST /api/auth/verify-email` no longer returns the account payload to an unauthenticated caller.
- The CSRF token is rotated at successful login. The frontend clears any cached pre-login token and warms the new one, and the API client reuses its cached token for later mutations instead of refetching on every request.
- Any admin change to `is_active` now increments `user.session_version`, invalidating existing sessions for that account.
- Password-reset token verification is now `POST /api/auth/verify-reset-token` with the token in a JSON body. The token is no longer accepted in a URL query string.

### Authorization hardening

- Counsellor note updates and deletes now re-check the counsellor's active student assignment, not just historic note ownership. A revoked assignment blocks further edits or deletion of notes created while the assignment was active.

### PII-safe error handling

- Database integrity and unexpected-error logs no longer include raw SQLAlchemy exception text or stack traces that may contain personal data.
- Unexpected errors no longer return raw exception messages or exception types, even in debug mode. Clients receive a generic structured JSON error.

## 3. Verification

All commands were run on 2026-11-24.

| Check | Result |
| --- | --- |
| `python -m compileall -q app wsgi.py` | Passed with no output |
| Targeted backend security set | **55 passed in 73.38s** |
| Full backend suite: `python -m pytest app/tests -o addopts="" -q` | **100 passed in 89.37s** |
| Frontend tests: `npm test -- --run` | **14 passed** across 4 files |
| Production build: `npm run build` | **Succeeded** in 15.05s; 3094 modules transformed |
| Migration head check | `9c4d7e2a1f60 (head)`, unchanged |

The targeted set covered configuration, authentication, security, privileged/admin-counsellor flows and counsellor note flows. The full backend suite includes the existing career recommendation, ML, skill-gap, roadmap, registration and role-matrix tests, so the working demo functionality was preserved.

## 4. Scope boundaries and remaining work

- Redis-backed rate limiting is **not** implemented in Phase 1. The existing application-level SQLite fixed-window limiter remains; distributed rate limiting will be evaluated with the Phase 6 infrastructure work.
- Cross-school tenant isolation, PostgreSQL RLS, institution memberships and scoped institution admins are Phase 3–4 work. No cross-school isolation claim is made in this phase.
- Consent ledger and guardian-consent workflows are Phase 4–5 work.
- Production hosting, AWS Mumbai resources, backups, monitoring and DR are Phase 6 work.
- No security, legal, DPDP or production-readiness compliance claim is made. Qualified legal review and environment verification remain required.

## 5. Phase 2 preconditions

Phase 2 is the PostgreSQL migration. Before it begins:

1. Create and verify a fresh backup of the SQLite database.
2. Rehearse the additive migration on a copy.
3. Verify users, records and relationships, including preserved password hashes.
4. Test restore and rollback paths.
5. Report the exact planned schema changes before applying them to a live target.
