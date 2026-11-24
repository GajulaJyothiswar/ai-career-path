"""Compare two PostgreSQL databases after dump/restore.

The comparison is order-independent by primary key and never prints stored
password hashes. It reports table counts, row checksums and a password-hash
fingerprint.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import sqlalchemy as sa

from scripts.phase2_pg_rehearsal import EXCLUDED_TABLES, table_checksum


def fingerprint(url: str) -> dict:
    engine = sa.create_engine(url, future=True)
    inspector = sa.inspect(engine)
    tables = sorted(
        table for table in inspector.get_table_names() if table not in EXCLUDED_TABLES
    )
    result: dict = {"tables": {}, "password_hash_sha256": None}

    with engine.connect() as connection:
        for table in tables:
            columns = [column["name"] for column in inspector.get_columns(table)]
            primary_key = (
                inspector.get_pk_constraint(table).get("constrained_columns") or None
            )
            result["tables"][table] = table_checksum(
                connection, table, columns, None, True, primary_key
            )

        rows = connection.execute(
            sa.text("SELECT id, password_hash FROM users ORDER BY id")
        ).fetchall()
        payload = json.dumps(
            [[row[0], row[1]] for row in rows],
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        result["password_hash_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    engine.dispose()
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--restored-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    source = fingerprint(args.source_url)
    restored = fingerprint(args.restored_url)

    failures: list[str] = []
    all_tables = sorted(set(source["tables"]) | set(restored["tables"]))
    for table in all_tables:
        left = source["tables"].get(table)
        right = restored["tables"].get(table)
        if left is None or right is None:
            failures.append(f"table missing: {table}")
        elif left["row_count"] != right["row_count"]:
            failures.append(f"row count differs: {table}")
        elif left["sha256"] != right["sha256"]:
            failures.append(f"checksum differs: {table}")

    password_equal = source["password_hash_sha256"] == restored["password_hash_sha256"]
    if not password_equal:
        failures.append("password hash fingerprint differs")

    result = {
        "ran_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_database": sa.engine.make_url(args.source_url).database,
        "restored_database": sa.engine.make_url(args.restored_url).database,
        "tables": all_tables,
        "table_count": len(all_tables),
        "source_password_hash_sha256": source["password_hash_sha256"],
        "restored_password_hash_sha256": restored["password_hash_sha256"],
        "password_hash_equal": password_equal,
        "failures": failures,
        "passed": not failures,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("passed", "table_count", "password_hash_equal", "failures")}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
