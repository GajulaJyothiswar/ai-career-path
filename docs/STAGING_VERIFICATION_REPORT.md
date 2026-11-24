# Controlled Staging PostgreSQL Verification Report

**Date:** 2026-11-24  
**Branch:** `phase/2-postgresql-migration`  
**Approved scope:** Controlled staging PostgreSQL cutover only  
**Production cutover:** **Not performed**  
**Phase 3:** **Not started; approval required**

## 1. Status

A separate staging environment now runs against PostgreSQL database
`pathfinder_staging`. The application's live SQLite database and the Phase 2
rehearsal evidence were preserved. Staging verification, backup and restore
checks, frontend tests and production build passed.

Linux runtime driver verification remains **pending**. WSL/Docker installation
was declined, and no external Linux CI/AWS/SSH environment was reachable from
this repository. The manylinux wheel preflight from Phase 2 remains valid, but
it does not replace the required runtime connectivity check.

## 2. Safety boundaries

- The original SQLite database `backend/instance/career_path.db` was not
  modified. Its SHA-256 remains
  `66da735a29e85bf247940670b89f93416b65edd16d051cae78400400a2707d37`.
- The verified SQLite snapshot
  `65621926dd35597aab1b0dfdf61ddfed13c0eb60b7ecb709bfcde4d12081d41c` was used
  as the staging data source.
- Phase 2 canonical, API and restore validation evidence was not overwritten.
- No `.env`, production configuration, `wsgi.py`, or active `DATABASE_URL` was
  switched to PostgreSQL.
- No production credentials were created, committed, or printed.
- Windows Application Control and other security protections were left enabled.

## 3. Staging configuration

A dedicated `staging` Flask environment was added in `backend/app/config.py`.
It is intentionally fail-closed:

- requires `FLASK_ENV=staging`;
- requires an explicit `postgresql+psycopg://` `DATABASE_URL`;
- rejects SQLite and plain/unspecified drivers;
- requires a `SECRET_KEY` of at least 32 characters;
- requires a non-empty, explicit `TRUSTED_HOSTS` allowlist with no wildcards;
- requires an explicit `CORS_ORIGINS` allowlist with no wildcard;
- disables `DEBUG`, `TESTING` and `DEV_OTP_TO_CONSOLE`;
- leaves HTTPS/HSTS/secure-cookie flags configurable for TLS-exposed staging.

`backend/.env.staging.example` documents the configuration with placeholders
only. No real secret or credential is stored in the repository.

Runtime values for the local staging run were supplied per shell session:

| Setting | Value |
| --- | --- |
| `FLASK_ENV` | `staging` |
| `DATABASE_URL` | `postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_staging` |
| `TRUSTED_HOSTS` | `localhost,127.0.0.1` |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` |
| Cookie/HTTPS flags | explicitly disabled for local HTTP staging |

The staging secret was generated at run time and is not recorded here.

## 4. Staging database build

`pathfinder_staging` was created from the verified snapshot and migrated with
the existing Alembic chain to head `9c4d7e2a1f60`. The deterministic ETL loaded
the same 29 application tables used in Phase 2.

Pre-workflow validation against the snapshot passed with zero failures before
any staging workflow test mutated the database.

Evidence:

- `...\20261124T025603Z\staging\phase2_pg_load.json`
- `...\20261124T025603Z\staging\phase2_pg_validation.json`

## 5. Staging workflow verification

`backend/scripts/staging_verify.py` ran 64 checks against `pathfinder_staging`.
All 64 passed with zero failures.

Verified areas:

- PostgreSQL `SELECT 1` connectivity and staging identity.
- Migrated student starts with **no profile**.
- Student login and `/api/auth/me`.
- Student profile created through the application on first read, reused on the
  second read, with exactly one database row.
- Profile write/read/update: district updated and read back from PostgreSQL.
- Questionnaire write, onboarding completion and interest/strength/skill
  relationships.
- Recommendation generation, persistence, save update, consented feedback and
  profile/recommendation/career relationships.
- Roadmap generation, task rows, detail read, status update, task completion,
  progress calculation and regeneration preserving progress.
- Admin login, role, overview, student list, counsellor list and visibility of
  the migrated student.
- Counsellor login, role, overview, students and counsellor profile relationship.

Evidence:

- `...\20261124T025603Z\staging\staging_verification.json`

The harness returns a non-zero exit code on any failed check. It never prints
or records supplied passwords.

## 6. Backup and restoration

A custom-format backup of the live staging database was created after the
workflow verification. It was restored into a separate database
`pathfinder_staging_restore` and compared table by table.

| Item | Value |
| --- | --- |
| Backup file | `...\staging\staging_backup.dump` |
| Backup SHA-256 | `D341BB230CCDF1ABD779AADE63D74F1FB73AAE1F8FDADE5C9D2DC80B015E2771` |
| Tables compared | 29 |
| Row-count/checksum failures | 0 |
| Password-hash fingerprint | identical in staging and restored database |
| Result | PASS |

Evidence:

- `...\20261124T025603Z\staging\staging_restore_compare.json`

## 7. Test suites

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `python -m pytest app/tests -o addopts="" -q` | 103 passed in 144.02s |
| Frontend unit tests | `npm test` | 14 passed (4 files) |
| Frontend production build | `npm run build` | built in 14.79s |
| Staging workflow verification | `python -m scripts.staging_verify ...` | 64 checks passed |
| Staging backup comparison | `python -m scripts.pg_compare_databases ...` | 29 tables matched, 0 failures |

The repository pytest suite uses in-memory SQLite by design. PostgreSQL
behaviour was verified by the staging harness against `pathfinder_staging`.

## 8. Linux driver and runtime connectivity

**Result: PENDING — not verified.**

The required Linux runtime check could not be executed from this environment:

- WSL2/Ubuntu installation was explicitly declined.
- Docker installation was also declined.
- The repository has no Git remote, so GitHub Actions could not be triggered.
- No AWS CLI/profile, SSH target, or authenticated CI CLI was available.
- A non-authenticated public runner with PostgreSQL connectivity was not
  available.

A manylinux `cp312` wheel preflight for `psycopg[binary]==3.3.9` succeeded
during Phase 2, but wheel availability is not runtime connectivity. A
ready-to-run GitHub Actions workflow is included at
`.github/workflows/linux-driver-check.yml`. It installs the pinned dependency
on `ubuntu-latest`, starts a PostgreSQL service, runs `SELECT 1`, and checks
SQLAlchemy connectivity through `scripts/check_pg_driver.py`.

No Linux runtime pass is claimed. This item must be completed before production
cutover or Phase 3 approval.

## 9. Rollback procedure

No live application configuration was changed, so the primary rollback is to
continue using the existing SQLite application unchanged.

1. Stop any staging-only process or verification command. No production
   process is affected.
2. Keep `backend/.env` unchanged. The active application continues to use
   `sqlite:///career_path.db`.
3. To discard staging data completely, drop `pathfinder_staging` and
   `pathfinder_staging_restore`. This does not affect SQLite or Phase 2
   rehearsal databases.
4. To roll staging back to its post-verification backup:
   - drop and recreate `pathfinder_staging`;
   - restore `staging_backup.dump` with `pg_restore --clean --if-exists
     --no-owner --no-privileges`;
   - rerun `scripts/pg_compare_databases.py` against the restored copy.
5. To rebuild staging from the original data baseline, drop and recreate
   `pathfinder_staging`, rerun Alembic upgrade, rerun the Phase 2 ETL from the
   verified snapshot, and rerun `phase2_pg_rehearsal validate`.
6. The original SQLite file remains recoverable from both its verified snapshot
   and its original hash recorded in Section 2. Do not delete either the live
   file or the backup directory.

## 10. Limitations

- Linux runtime connectivity is pending the WSL2/Ubuntu environment.
- Local staging uses HTTP and non-secure cookies by default; a TLS-exposed
  staging deployment must set the secure-cookie, HSTS and host options.
- The migrated student password used for verification is the repository fixture
  credential; the original user-supplied demo password was not provided.
- No production infrastructure, secret store, TLS termination, backup
  automation or monitoring was validated.
- No production readiness or compliance claim is made.

## 11. Decision gate

Staging cutover is complete on the Windows-hosted PostgreSQL staging database,
subject to the pending Linux runtime check. Production cutover was not
performed. Phase 3 must not begin until the Linux check is recorded and explicit
approval is given.
