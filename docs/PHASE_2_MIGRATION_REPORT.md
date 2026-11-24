# Phase 2 PostgreSQL Migration Rehearsal Report

**Date:** 2026-11-24  
**Branch:** `phase/2-postgresql-migration`  
**Base commit:** `5797ab6` (Phase 1 security hardening)  
**Status:** Rehearsal complete. **No live cutover was performed.**

## 1. Outcome

The SQLite database was backed up, inspected, and migrated into isolated local
PostgreSQL 17.12 rehearsal databases. Row counts, row-level checksums, primary
keys, foreign keys, sequences, password hashes, Alembic head, API compatibility,
and backup/restore were verified. The application remains on SQLite.

No UI changes, school features, live configuration changes, or production
deployments were made. The application's `.env`, `wsgi.py`, and active
`DATABASE_URL` were not switched to PostgreSQL.

## 2. Safety boundaries

- The live SQLite file was never opened for writing by the migration tooling.
- ETL source was a verified read-only snapshot, never
  `backend/instance/career_path.db`.
- ETL targets were new, isolated databases:
  - `pathfinder_phase2` — canonical migration rehearsal
  - `pathfinder_phase2_api` — disposable SQLAlchemy/API smoke target
  - `pathfinder_phase2_restore` — PostgreSQL restore verification target
- Temporary admin and counsellor accounts were created only in
  `pathfinder_phase2_api`.
- The smoke harness seeded one `StudentProfile` directly in
  `pathfinder_phase2_api` to work around a pre-existing application issue; no
  application code was changed and the canonical/restore databases were not
  modified by that workaround.
- No existing record was deleted or overwritten in the source database.

## 3. SQLite backup and inspection

### Backup

| Item | Value |
| --- | --- |
| Original file | `backend/instance/career_path.db` |
| Original SHA-256 before backup | `66da735a29e85bf247940670b89f93416b65edd16d051cae78400400a2707d37` |
| Original SHA-256 after backup | `66da735a29e85bf247940670b89f93416b65edd16d051cae78400400a2707d37` |
| Original SHA-256 at final check | `66da735a29e85bf247940670b89f93416b65edd16d051cae78400400a2707d37` |
| Original size | 667,648 bytes |
| Backup directory | `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z` |
| Snapshot | `career_path_snapshot.db` |
| Snapshot SHA-256 | `65621926dd35597aab1b0dfdf61ddfed13c0eb60b7ecb709bfcde4d12081d41c` |
| Snapshot size | 667,648 bytes |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA quick_check` | `ok` |
| Manifest | `backup_manifest.json` |

The backup manifest is:

`C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\backup_manifest.json`

### Inspection

Inspection record:

- `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\sqlite_inspection.json`
- `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\sqlite_inspection.md`

Findings:

- 30 SQLite tables, including `alembic_version`.
- 455 total rows; 454 rows in the 29 application data tables.
- `PRAGMA foreign_key_check` returned no violations.
- Schema details recorded: columns, primary keys, foreign keys, indexes, and
  relationships.
- Password hashes were inspected without exposing their values:
  - method prefix: `pbkdf2:sha256:600000`
  - total length: 102 characters
  - salt length: 16 characters
  - digest length: 64 characters
  - all user hashes present.

Row counts:

| Table | Rows | Table | Rows |
| --- | ---: | --- | ---: |
| `activity_logs` | 8 | `learning_resources` | 14 |
| `alembic_version` | 1 | `learning_roadmaps` | 0 |
| `career_interests` | 69 | `password_reset_tokens` | 0 |
| `career_opportunities` | 63 | `rate_limit_counters` | 0 |
| `career_required_skills` | 91 | `recommendations` | 0 |
| `career_strengths` | 63 | `roadmap_tasks` | 0 |
| `careers` | 21 | `skill_gap_reports` | 0 |
| `counsellor_profiles` | 0 | `skills` | 35 |
| `courses` | 44 | `strengths` | 9 |
| `dataset_versions` | 1 | `student_counsellor_assignments` | 0 |
| `education_pathways` | 17 | `student_feedback` | 0 |
| `email_verification_otps` | 0 | `student_interests` | 0 |
| `guidance_notes` | 0 | `student_profiles` | 0 |
| `interests` | 18 | `student_skills` | 0 |
| `student_strengths` | 0 | `users` | 1 |

The `alembic_version` row was verified separately and excluded from the data
ETL.

## 4. PostgreSQL rehearsal environment

### Source and authenticity

| Item | Value |
| --- | --- |
| Source URL | `https://sbp.enterprisedb.com/getfile.jsp?fileid=1260728` |
| Archive | `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_postgres\postgresql-17.12-windows-x64-binaries.zip` |
| Archive size | 386,262,342 bytes |
| Archive SHA-256 | `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91` |
| Reported versions | `postgres`, `pg_dump`, `pg_restore` 17.12 |
| Authenticode | Valid; signer EnterpriseDB Corporation |

EDB does not publish a checksum for this archive, so the local SHA-256 and
Authenticode signature were recorded.

### Local cluster

| Item | Value |
| --- | --- |
| Binaries | `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_postgres\pgsql\bin` |
| Data directory | `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_pgdata` |
| Host/port | `127.0.0.1:5432` |
| Authentication | Local rehearsal `trust` auth only |
| Driver | `psycopg[binary]==3.3.9`, executed with `PSYCOPG_IMPL=python` against signed EDB `libpq.dll` |

The pip-provided `psycopg` binary DLL was blocked by host Application Control.
The pure-Python psycopg implementation was used with the signed EDB `libpq.dll`
from the extracted archive. This is a rehearsal workaround and must be
resolved before any production deployment.

## 5. Schema migration

The existing Alembic chain was applied to the empty rehearsal databases:

```text
2d2837326b6a -> 974bb633b3b1 -> b8f1c2d3a4e5 -> 9c4d7e2a1f60
```

Verified head on the canonical and API databases:

```text
9c4d7e2a1f60 (head)
```

No new migration revision was required for the rehearsal.

## 6. Data load

The ETL script read only the verified snapshot and refused to run if pointed at
the live application database.

Behaviour:

- Parent tables inserted before child tables using FK dependency order.
- Explicit primary keys preserved.
- JSON text decoded and normalized.
- SQLite booleans converted to PostgreSQL booleans.
- Datetimes normalized to UTC-aware values.
- `Numeric(5,2)` values preserved as decimals.
- PostgreSQL sequences repaired with `setval`; 25 sequence repairs recorded.
- Load results:
  - canonical database: same counts as listed above
  - API database: same counts as listed above
  - 454 application rows migrated; `alembic_version` excluded

Load records:

- `...\20261124T025603Z\canonical\phase2_pg_load.json`
- `...\20261124T025603Z\api\phase2_pg_load.json`

## 7. Data validation

Validation was run against all three PostgreSQL databases. All three passed
with zero failures:

| Database | Result | Tables | Failures |
| --- | --- | ---: | ---: |
| `pathfinder_phase2` | PASS | 29 | 0 |
| `pathfinder_phase2_api` | PASS | 29 | 0 |
| `pathfinder_phase2_restore` | PASS | 29 | 0 |

For each database:

- Alembic head was `9c4d7e2a1f60`.
- Table sets matched.
- All 29 application-table row counts matched SQLite.
- All 29 row-level checksums matched after UTC normalization.
- 25 sequence checks passed.
- SQLite `PRAGMA foreign_key_check` returned zero violations.
- Primary keys and foreign keys matched across all 29 tables.
- Index and unique-constraint metadata was recorded. SQLite exposes composite
  primary keys on association tables as auto-indexes; PostgreSQL represents
  them as composite primary keys. No missing uniqueness was found.
- Password hashes matched exactly by user ID.

Password-hash evidence:

- Exact hash equality: PASS
- Hash-set SHA-256 (same value in all three databases):
  `837525a7d056e11aae35882b79a9dd1993ae3c444ea01206336d3d190b180df7`
- Stored hash values were never printed in the report or validation output.

Validation records:

- `...\20261124T025603Z\canonical\phase2_pg_validation.json`
- `...\20261124T025603Z\api\phase2_pg_validation.json`
- `...\20261124T025603Z\restore\phase2_pg_validation.json`

## 8. Login and application compatibility

### Password and login check

- Exact password-hash preservation was verified first.
- The migrated hash was verified against the repository's known fixture
  password, with the user's explicit approval.
- The migrated hash is `pbkdf2:sha256:600000`.

**Limitation:** the original user-supplied demo password was not provided.
Login compatibility was therefore exercised with the repository fixture
password, not with a user-confirmed credential. This does not weaken the exact
hash-equality result, but the original credential itself was not exercised.

### API smoke test

Executed against `pathfinder_phase2_api`:

- SQLAlchemy connectivity: PASS (`SELECT 1`)
- Public endpoints: `/api/health`, `/api/careers`
- Student endpoints: login, `/api/auth/me`, profile, options, activity,
  summary, model status, skill gap, roadmaps, preferences update
- Admin endpoints: login, overview, students, counsellors, catalogue options,
  careers, pathways, courses, skills, learning resources, activity
- Counsellor endpoints: login, overview, students

Final result:

- 32/32 checks passed
- 0 failures
- Database: `pathfinder_phase2_api`

Record:

`C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\api\phase2_api_smoke.json`

### Pre-existing application issue found

The first smoke run produced six 500 responses because
`get_or_create_profile()` did not persist a newly created `StudentProfile`.
This was reproduced on SQLite as well, so it is not a PostgreSQL regression.
The smoke harness seeded the profile directly in the disposable API database.
Fixing that application issue is out of Phase 2 scope and should be handled as
a separate change.

## 9. PostgreSQL backup and restore

Backup command target:

`C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\phase2_pg_backup.dump`

| Item | Value |
| --- | --- |
| Format | PostgreSQL custom format |
| SHA-256 | `d0ba37030a0e8592f544525ffd15cd41852f7f15f580f65ab532cb02d4da69b1` |

The dump was restored into `pathfinder_phase2_restore` with `pg_restore` using
`--clean --if-exists --no-owner --no-privileges`. The restored database then
passed the same full validation suite: 29 tables, all counts/checksums/
sequences/password hashes/constraints checks passed, zero failures.

Restore procedures are documented in `docs/PHASE_2_RESTORE_PROCEDURE.md`.

## 10. Test suites

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `python -m pytest app/tests -o addopts="" -q` | 100 passed in 123.57s |
| Frontend unit tests | `npm test` | 14 passed (4 files) |
| Frontend production build | `npm run build` | built in 18.68s |
| PostgreSQL API smoke | `python -m scripts.phase2_api_smoke ...` | 32 checks passed |

Note: the repository pytest suite uses in-memory SQLite by design. PostgreSQL
endpoint compatibility was verified by the separate API smoke harness.

## 11. Issues encountered and resolutions

1. `Invoke-WebRequest` from EDB was dropped by the remote host. Retried with
   `curl.exe -L --fail --retry 5 --continue-at -`; download completed.
2. Earlier `winget` PostgreSQL install was cancelled by the user, and a
   `pgembed` `initdb` attempt was blocked by Application Control. Official
   signed EDB binaries were used instead.
3. The pip `psycopg` binary DLL was blocked by Application Control. Used
   `PSYCOPG_IMPL=python` with the signed EDB `libpq.dll`.
4. The first Alembic run failed because of the blocked binary driver. Reran
   with the pure-Python driver configuration; head reached `9c4d7e2a1f60`.
5. `createdb --if-not-exists` is unsupported by the EDB binary. The helper was
   changed to check existence with `psql` before creating a database.
6. ETL initially failed with `NameError: insert is not defined`; added the
   SQLAlchemy `insert` import and reran successfully.
7. Validation initially failed because PostgreSQL `json` columns cannot be
   directly used in `ORDER BY`; checksum ordering was changed to primary-key
   order.
8. Validation then hit a lambda variable typo (`r` vs `row`); corrected.
9. Checksums initially differed because PostgreSQL returned equivalent
   timestamps with a `+05:30` offset while SQLite stored UTC. Timestamps are
   now normalized to UTC before hashing; all checksums then matched.
10. The password-hash check lacked an explicit `passed` flag; added.
11. API smoke initially showed six 500s from the pre-existing
    `get_or_create_profile()` issue; the disposable API copy was seeded and all
    checks then passed.

These were rehearsal-tooling or pre-existing application issues. No data loss
or migration mismatch remained after resolution.

## 12. Commands used

PowerShell environment for PostgreSQL operations:

```powershell
$env:PATH = 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_postgres\pgsql\bin;' + $env:PATH
$env:PSYCOPG_IMPL = 'python'
```

From `backend/`:

```powershell
python -m scripts.phase2_pg_server version
python -m scripts.phase2_pg_server init
python -m scripts.phase2_pg_server start
python -m scripts.phase2_pg_server createdb --database pathfinder_phase2
python -m scripts.phase2_pg_server createdb --database pathfinder_phase2_api
python -m scripts.phase2_pg_server createdb --database pathfinder_phase2_restore

$env:FLASK_ENV = 'development'
$env:DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_phase2'
python -m flask --app wsgi.py db upgrade
python -m flask --app wsgi.py db heads

python -m scripts.phase2_pg_rehearsal load `
  --sqlite 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db' `
  --pg-url 'postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_phase2' `
  --output-dir 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\canonical'

python -m scripts.phase2_pg_rehearsal validate `
  --sqlite 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db' `
  --pg-url 'postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_phase2' `
  --output-dir 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\canonical'
```

Equivalent `load`/`validate` commands were run for `pathfinder_phase2_api` and
`pathfinder_phase2_restore`.

Backup/restore:

```powershell
python -m scripts.phase2_pg_server dump `
  --database pathfinder_phase2 `
  --file 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\phase2_pg_backup.dump'

python -m scripts.phase2_pg_server restore `
  --database pathfinder_phase2_restore `
  --file 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\phase2_pg_backup.dump'
```

API smoke test used the fixture password via environment variables:

```powershell
$env:FLASK_ENV = 'development'
$env:DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_phase2_api'
$env:PF_SMOKE_STUDENT_EMAIL = '<migrated fixture email>'
$env:PF_SMOKE_STUDENT_PASSWORD = '<repository fixture password>'
python -m scripts.phase2_api_smoke `
  --output 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\api\phase2_api_smoke.json'
```

The literal password is intentionally not reproduced here.

## 13. Not verified / not claimed

- No live cutover or application database switch was performed.
- No production infrastructure was provisioned.
- No AWS costs were incurred or approved in this phase.
- No PostgreSQL RLS, institution memberships, tenant scoping, or school
  onboarding was implemented; those belong to later phases.
- No guardian-consent workflow or DPDP compliance claim is made. Qualified
  legal review remains required.
- No official eligibility or admission facts were invented; catalogue data was
  migrated as-is with its existing verification fields.
- No claim of production readiness or legal/security compliance is made from
  this rehearsal alone.
- Evidence files are in the approved temp directory and are not committed; the
  hashes above identify the exact artifacts used.

## 14. Decision gate

Phase 2 is complete as a migration rehearsal. The live application remains on
SQLite. The application must not be switched to PostgreSQL until explicit
approval is given after review of this report.
