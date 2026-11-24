# Phase 2 Restore and Rollback Procedure

## Safety principle

No restore command in this document modifies the live application database by
default. The original SQLite database at `backend/instance/career_path.db` is
preserved throughout the Phase 2 rehearsal.

## SQLite verified backup

- Snapshot: `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db`
- Manifest: `C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\backup_manifest.json`
- Snapshot SHA-256: `65621926dd35597aab1b0dfdf61ddfed13c0eb60b7ecb709bfcde4d12081d41c`
- Original SHA-256: `66da735a29e85bf247940670b89f93416b65edd16d051cae78400400a2707d37`

### Verify the snapshot

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db'
```

Expected: `65621926dd35597aab1b0dfdf61ddfed13c0eb60b7ecb709bfcde4d12081d41c`

### Restore to a safe alternate location

```powershell
$restored = 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\restored_career_path.db'
Copy-Item -LiteralPath 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db' -Destination $restored
Get-FileHash -Algorithm SHA256 -LiteralPath $restored
```

The restored hash must match the snapshot hash. The restored copy can be opened
with SQLite and checked with `PRAGMA integrity_check` before any further use.

### Rollback of the live application

If a future, explicitly approved cutover is performed and later rolled back, the
application configuration must be returned to its original SQLite connection and
the application restarted. Only then should the verified snapshot be copied over
`backend/instance/career_path.db`, after taking a fresh backup of the PostgreSQL
state and recording approval. This step is intentionally not part of Phase 2.

## PostgreSQL rehearsal backup and restore

The canonical rehearsal database is `pathfinder_phase2`. The restore target is a
separate database, `pathfinder_phase2_restore`.

### Create a custom-format backup

```powershell
python -m scripts.phase2_pg_server dump `
  --database pathfinder_phase2 `
  --file 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\phase2_pg_backup.dump'
```

### Restore into the separate rehearsal restore database

```powershell
python -m scripts.phase2_pg_server restore `
  --database pathfinder_phase2_restore `
  --file 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\phase2_pg_backup.dump'
```

### Verify the restored database

Run the Phase 2 validation script against `pathfinder_phase2_restore` using the
same SQLite snapshot. All counts, checksums, password-hash comparisons, and
constraint checks must pass.

```powershell
python -m scripts.phase2_pg_rehearsal validate `
  --sqlite 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_backups\20261124T025603Z\career_path_snapshot.db' `
  --pg-url 'postgresql://postgres@127.0.0.1:5432/pathfinder_phase2_restore'
```

## No live cutover

These commands operate only on isolated rehearsal databases and temp-directory
copies. The live application remains on SQLite until explicit approval is given.
