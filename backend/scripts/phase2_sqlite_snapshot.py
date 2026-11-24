"""Create and verify a read-only SQLite snapshot for Phase 2 migration rehearsal.

The source database is opened in read-only mode and hashed before and after the
backup. The backup is made with SQLite's online backup API and verified with
integrity/quick checks before any migration work is attempted.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = BACKEND_DIR / "instance" / "career_path.db"
DEFAULT_BACKUP_ROOT = Path(
    "C:/Users/gajul/AppData/Local/Temp/opencode/phase2_backups"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_only_connection(path: Path) -> sqlite3.Connection:
    uri = f"file:{path.as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def table_names(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def row_counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        for table in table_names(connection)
    }


def create_snapshot(source: Path, backup_root: Path) -> dict:
    if not source.exists():
        raise SystemExit(f"Source database not found: {source}")

    source_before = sha256(source)
    stat = source.stat()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = backup_root / stamp
    backup_dir.mkdir(parents=True, exist_ok=False)
    backup_path = backup_dir / "career_path_snapshot.db"
    manifest_path = backup_dir / "backup_manifest.json"

    source_connection = read_only_connection(source)
    backup_connection = sqlite3.connect(backup_path)
    try:
        source_connection.backup(backup_connection)
    finally:
        backup_connection.close()
        source_connection.close()

    source_after = sha256(source)
    if source_before != source_after:
        raise SystemExit("Source database changed during backup; aborting.")

    verification_connection = read_only_connection(backup_path)
    try:
        integrity = verification_connection.execute("PRAGMA integrity_check").fetchone()[0]
        quick_check = verification_connection.execute("PRAGMA quick_check").fetchone()[0]
        counts = row_counts(verification_connection)
    finally:
        verification_connection.close()

    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_path": str(source),
        "source_sha256_before": source_before,
        "source_sha256_after": source_after,
        "source_size_bytes": stat.st_size,
        "source_modified_utc": datetime.fromtimestamp(
            stat.st_mtime, tz=timezone.utc
        ).isoformat(),
        "backup_path": str(backup_path),
        "backup_sha256": sha256(backup_path),
        "backup_size_bytes": backup_path.stat().st_size,
        "integrity_check": integrity,
        "quick_check": quick_check,
        "table_count": len(counts),
        "row_counts": counts,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main() -> None:
    source = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_SOURCE
    backup_root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else DEFAULT_BACKUP_ROOT
    manifest = create_snapshot(source, backup_root)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
