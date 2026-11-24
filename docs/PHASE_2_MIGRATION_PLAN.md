# Phase 2 PostgreSQL Migration Rehearsal Plan

## Scope and safety boundaries

This plan covers a rehearsal only. It does **not** switch the application to
PostgreSQL, change the user interface, add school features, or modify the live
SQLite database.

The live source database is:

`backend/instance/career_path.db`

The rehearsal source is the read-only snapshot created in Phase 2 Step 1:

`C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db`

## Planned changes

1. Preserve the live SQLite database unchanged and re-verify its SHA-256 before
   and after the rehearsal.
2. Use the official PostgreSQL 17.12 Windows x64 binaries archive from EDB in
   the approved temp directory. Record source URL, local SHA-256, and executable
   version.
   - Source: `https://sbp.enterprisedb.com/getfile.jsp?fileid=1260728`
   - Local archive: `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_postgres\postgresql-17.12-windows-x64-binaries.zip`
   - Archive SHA-256: `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91`
   - EDB publishes no checksum for this archive; authenticity was checked via
     a valid Authenticode signature on `initdb.exe` (EnterpriseDB Corporation).
   - Reported versions: `postgres`, `pg_dump`, and `pg_restore` 17.12.
3. Initialize a local PostgreSQL cluster under:

   `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_pgdata`

4. Create separate development databases:
   - `pathfinder_phase2` - canonical migration rehearsal target
   - `pathfinder_phase2_api` - disposable copy for SQLAlchemy/API smoke tests
   - `pathfinder_phase2_restore` - target for PostgreSQL restore verification

5. Apply the existing Alembic migrations to an empty PostgreSQL database and
   verify the head remains `9c4d7e2a1f60`.
6. Copy data from the SQLite snapshot into PostgreSQL deterministically:
   - preserve explicit primary keys
   - insert parent tables before child tables
   - decode JSON and normalize SQLite boolean/integer and datetime values
   - repair PostgreSQL sequences after the load
7. Validate:
   - all table row counts
   - primary keys and foreign keys
   - unique indexes and constraints
   - exact password-hash string preservation without exposing hash values
   - user login compatibility
   - student, counsellor, career, and course integrity
8. Verify application compatibility:
   - SQLAlchemy connectivity using the PostgreSQL driver
   - existing API endpoints
   - student, admin, and counsellor workflows
   - full backend and frontend test suites
9. Verify PostgreSQL backup/restore with `pg_dump` and `pg_restore`.
10. Document rollback and restore commands.
11. Produce a detailed migration report and wait for explicit approval before
    changing the application's active database.

## Reversibility

- The live SQLite database is not deleted, overwritten, or connected by the
  rehearsal ETL.
- PostgreSQL rehearsal databases are isolated from application configuration
  until an explicitly approved cutover.
- SQLite restore is documented from the verified backup snapshot.
- PostgreSQL restore is verified into a separate database.
