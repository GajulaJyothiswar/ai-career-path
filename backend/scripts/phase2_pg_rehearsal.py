"""Deterministic SQLite -> PostgreSQL rehearsal load and validation.

This script never opens the live application database for writing. It copies
rows from an explicit SQLite snapshot into an isolated PostgreSQL database,
preserving primary keys and exact password-hash strings. Password values are
never printed; only lengths and digests are recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import JSONB

DEFAULT_SQLITE = Path(
    "C:/Users/gajul/AppData/Local/Temp/opencode/phase2_backups/"
    "20261124T025603Z/career_path_snapshot.db"
)
DEFAULT_OUTPUT_DIR = Path(
    "C:/Users/gajul/AppData/Local/Temp/opencode/phase2_backups/"
    "20261124T025603Z"
)
EXCLUDED_TABLES = {"alembic_version"}
EXPECTED_HEAD = "9c4d7e2a1f60"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def connect_sqlite(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise SystemExit(f"SQLite snapshot not found: {path}")
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def sqlite_tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row["name"] for row in rows]


def sqlite_columns(connection: sqlite3.Connection, table: str) -> list[str]:
    rows = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [row["name"] for row in rows]


def sqlite_primary_key(connection: sqlite3.Connection, table: str) -> list[str]:
    rows = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [row["name"] for row in sorted(rows, key=lambda row: row["pk"]) if row["pk"]]


def sqlite_foreign_keys(connection: sqlite3.Connection, table: str) -> list[dict]:
    rows = connection.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
    return [
        {
            "from": row["from"],
            "table": row["table"],
            "to": row["to"],
            "on_update": row["on_update"],
            "on_delete": row["on_delete"],
        }
        for row in rows
    ]


def dependency_order(connection: sqlite3.Connection) -> list[str]:
    tables = [table for table in sqlite_tables(connection) if table not in EXCLUDED_TABLES]
    dependencies = {
        table: {
            fk["table"]
            for fk in sqlite_foreign_keys(connection, table)
            if fk["table"] in tables and fk["table"] != table
        }
        for table in tables
    }
    ordered: list[str] = []
    remaining = set(tables)
    while remaining:
        ready = sorted(table for table in remaining if dependencies[table] <= set(ordered))
        if not ready:
            raise SystemExit(f"Circular SQLite FK dependency among: {sorted(remaining)}")
        ordered.extend(ready)
        remaining.difference_update(ready)
    return ordered


def is_json_type(column_type: Any) -> bool:
    return isinstance(column_type, (sa.JSON, JSONB))


def parse_datetime(value: str) -> datetime:
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def convert_value(value: Any, column: sa.Column) -> Any:
    if value is None:
        return None
    if is_json_type(column.type):
        if isinstance(value, (str, bytes, bytearray)):
            return json.loads(value)
        return value
    if isinstance(column.type, sa.Boolean):
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "t", "yes", "y"}
        return bool(value)
    if isinstance(column.type, sa.DateTime):
        return parse_datetime(value) if isinstance(value, str) else value
    if isinstance(column.type, sa.Date) and not isinstance(column.type, sa.DateTime):
        return date.fromisoformat(value) if isinstance(value, str) else value
    if isinstance(column.type, sa.Time):
        return time.fromisoformat(value) if isinstance(value, str) else value
    if isinstance(column.type, sa.Numeric):
        return Decimal(str(value))
    return value


def canonical_value(value: Any, column: sa.Column | None) -> Any:
    if value is None:
        return None
    if column is not None and is_json_type(column.type):
        if isinstance(value, (str, bytes, bytearray)):
            value = json.loads(value)
        return json.loads(json.dumps(value, sort_keys=True, default=str))
    if column is not None and isinstance(column.type, sa.Boolean):
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "t", "yes", "y"}
        return bool(value)
    if column is not None and isinstance(column.type, sa.DateTime):
        parsed = parse_datetime(value) if isinstance(value, str) else value
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc)
        return parsed.isoformat()
    if column is not None and isinstance(column.type, sa.Date) and not isinstance(column.type, sa.DateTime):
        parsed = date.fromisoformat(value) if isinstance(value, str) else value
        return parsed.isoformat()
    if column is not None and isinstance(column.type, sa.Time):
        parsed = time.fromisoformat(value) if isinstance(value, str) else value
        return parsed.isoformat()
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    return value


def table_checksum(
    connection: sqlite3.Connection | sa.Connection,
    table_name: str,
    columns: list[str],
    column_lookup: dict[str, sa.Column] | None,
    is_postgres: bool,
    primary_key: list[str] | None = None,
) -> dict:
    if primary_key:
        order_by = ", ".join(f'"{name}"' for name in primary_key)
    else:
        order_by = "ctid" if is_postgres else "rowid"
    quoted_columns = ", ".join(f'"{name}"' for name in columns)
    if is_postgres:
        rows = connection.execute(  # type: ignore[union-attr]
            sa.text(f"SELECT {quoted_columns} FROM \"{table_name}\" ORDER BY {order_by}")
        ).fetchall()
        row_values = [tuple(row) for row in rows]
    else:
        rows = connection.execute(  # type: ignore[union-attr]
            f'SELECT {quoted_columns} FROM "{table_name}" ORDER BY {order_by}'
        ).fetchall()
        row_values = [tuple(row) for row in rows]

    canonical_rows = [
        [canonical_value(value, column_lookup.get(name) if column_lookup else None) for name, value in zip(columns, row)]
        for row in row_values
    ]
    payload = json.dumps(canonical_rows, sort_keys=True, separators=(",", ":"), default=str)
    return {
        "row_count": len(canonical_rows),
        "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }


def require_snapshot(source: Path) -> str:
    live_source = (Path(__file__).resolve().parent.parent / "instance" / "career_path.db").resolve()
    if source.resolve() == live_source:
        raise SystemExit("Refusing to migrate from the live application database.")
    manifest = source.parent / "backup_manifest.json"
    if not manifest.exists():
        raise SystemExit(f"Missing backup manifest next to snapshot: {manifest}")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    expected = data.get("backup_sha256")
    actual = sha256_file(source)
    if expected != actual:
        raise SystemExit(f"SQLite snapshot hash mismatch. Expected {expected}, got {actual}.")
    return actual


def load(sqlite_path: Path, pg_url: str, output_dir: Path) -> dict:
    snapshot_sha = require_snapshot(sqlite_path)
    engine = sa.create_engine(pg_url, future=True)
    metadata = sa.MetaData()
    metadata.reflect(bind=engine)

    output: dict[str, Any] = {
        "sqlite_path": str(sqlite_path),
        "sqlite_sha256": snapshot_sha,
        "postgres_url_database": engine.url.database,
        "table_order": [],
        "loaded": {},
        "sequence_repairs": {},
    }

    with connect_sqlite(sqlite_path) as sqlite_conn, engine.begin() as pg_conn:
        ordered_tables = dependency_order(sqlite_conn)
        output["table_order"] = ordered_tables

        for table_name in ordered_tables:
            sqlite_cols = sqlite_columns(sqlite_conn, table_name)
            if table_name not in metadata.tables:
                raise SystemExit(f"PostgreSQL table missing: {table_name}")
            pg_table = metadata.tables[table_name]
            pg_col_names = list(pg_table.c.keys())
            missing = [name for name in sqlite_cols if name not in pg_col_names]
            if missing:
                raise SystemExit(f"SQLite columns missing in PostgreSQL {table_name}: {missing}")
            extra_required = [
                col.name
                for col in pg_table.c
                if col.name not in sqlite_cols
                and not col.nullable
                and col.default is None
                and col.server_default is None
                and not col.primary_key
            ]
            if extra_required:
                raise SystemExit(
                    f"Required PostgreSQL columns absent from SQLite {table_name}: {extra_required}"
                )

            rows = sqlite_conn.execute(
                f'SELECT {", ".join(chr(34) + name + chr(34) for name in sqlite_cols)} '
                f'FROM "{table_name}"'
            ).fetchall()
            converted = [
                {
                    name: convert_value(row[name], pg_table.c[name])
                    for name in sqlite_cols
                }
                for row in rows
            ]
            if converted:
                pg_conn.execute(insert(pg_table), converted)
            output["loaded"][table_name] = len(converted)

        for table_name, pg_table in metadata.tables.items():
            if table_name in EXCLUDED_TABLES:
                continue
            pk_columns = list(pg_table.primary_key.columns)
            if len(pk_columns) != 1 or not isinstance(pk_columns[0].type, sa.Integer):
                continue
            pk_name = pk_columns[0].name
            sequence = pg_conn.execute(
                sa.text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": table_name, "column_name": pk_name},
            ).scalar()
            if not sequence:
                continue
            max_value = pg_conn.execute(
                sa.select(sa.func.max(pg_table.c[pk_name]))
            ).scalar()
            if max_value is None:
                pg_conn.execute(
                    sa.text("SELECT setval(:sequence, 1, false)"),
                    {"sequence": sequence},
                )
                output["sequence_repairs"][table_name] = "setval(1, false)"
            else:
                pg_conn.execute(
                    sa.text("SELECT setval(:sequence, :max_value)"),
                    {"sequence": sequence, "max_value": int(max_value)},
                )
                output["sequence_repairs"][table_name] = f"setval({int(max_value)})"

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "phase2_pg_load.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    output["record_path"] = str(output_path)
    return output


def pg_constraints(engine: sa.Engine) -> dict:
    inspector = sa.inspect(engine)
    result = {}
    for table_name in sorted(inspector.get_table_names()):
        if table_name in EXCLUDED_TABLES:
            continue
        pk = inspector.get_pk_constraint(table_name)
        result[table_name] = {
            "primary_key": pk.get("constrained_columns", []),
            "foreign_keys": [
                {
                    "from": ", ".join(fk["constrained_columns"]),
                    "table": fk["referred_table"],
                    "to": ", ".join(fk["referred_columns"]),
                    "on_delete": fk.get("options", {}).get("ondelete"),
                }
                for fk in inspector.get_foreign_keys(table_name)
            ],
            "indexes": [
                {
                    "name": index["name"],
                    "unique": index["unique"],
                    "columns": index["column_names"],
                }
                for index in inspector.get_indexes(table_name)
            ],
            "unique_constraints": inspector.get_unique_constraints(table_name),
            "check_constraints": inspector.get_check_constraints(table_name),
        }
    return result


def sqlite_constraints(connection: sqlite3.Connection) -> dict:
    result = {}
    for table_name in sqlite_tables(connection):
        if table_name in EXCLUDED_TABLES:
            continue
        indexes = []
        for row in connection.execute(f'PRAGMA index_list("{table_name}")'):
            indexes.append(
                {
                    "name": row["name"],
                    "unique": bool(row["unique"]),
                    "columns": [
                        item["name"]
                        for item in connection.execute(f'PRAGMA index_info("{row["name"]}")')
                    ],
                }
            )
        result[table_name] = {
            "primary_key": sqlite_primary_key(connection, table_name),
            "foreign_keys": [
                {
                    "from": fk["from"],
                    "table": fk["table"],
                    "to": fk["to"],
                    "on_delete": fk["on_delete"],
                }
                for fk in sqlite_foreign_keys(connection, table_name)
            ],
            "indexes": indexes,
        }
    return result


def password_hash_check(sqlite_conn: sqlite3.Connection, pg_conn: sa.Connection) -> dict:
    sqlite_rows = sqlite_conn.execute(
        "SELECT id, password_hash FROM users ORDER BY id"
    ).fetchall()
    pg_rows = pg_conn.execute(
        sa.text("SELECT id, password_hash FROM users ORDER BY id")
    ).fetchall()
    sqlite_map = {row["id"]: row["password_hash"] for row in sqlite_rows}
    pg_map = {row[0]: row[1] for row in pg_rows}

    summaries = []
    for user_id in sorted(set(sqlite_map) | set(pg_map)):
        source_hash = sqlite_map.get(user_id)
        target_hash = pg_map.get(user_id)
        summaries.append(
            {
                "user_id": user_id,
                "present_in_sqlite": source_hash is not None,
                "present_in_postgres": target_hash is not None,
                "exact_match": source_hash == target_hash,
                "sqlite_length": len(source_hash) if isinstance(source_hash, str) else None,
                "postgres_length": len(target_hash) if isinstance(target_hash, str) else None,
            }
        )

    joined = "\x1f".join(
        f"{user_id}:{sqlite_map.get(user_id)}" for user_id in sorted(sqlite_map)
    )
    all_exact = all(item["exact_match"] for item in summaries) and set(sqlite_map) == set(
        pg_map
    )
    return {
        "passed": all_exact,
        "all_exact_matches": all_exact,
        "hash_set_sha256": hashlib.sha256(joined.encode("utf-8")).hexdigest(),
        "users": summaries,
    }


def validate(sqlite_path: Path, pg_url: str, output_dir: Path) -> dict:
    require_snapshot(sqlite_path)
    engine = sa.create_engine(pg_url, future=True)
    metadata = sa.MetaData()
    metadata.reflect(bind=engine)
    validation: dict[str, Any] = {
        "sqlite_path": str(sqlite_path),
        "postgres_url_database": engine.url.database,
        "checks": {},
        "failures": [],
        "constraints": {},
        "counts": {},
        "checksums": {},
        "sequences": {},
    }

    with connect_sqlite(sqlite_path) as sqlite_conn, engine.connect() as pg_conn:
        alembic_rows = pg_conn.execute(
            sa.text("SELECT version_num FROM alembic_version")
        ).fetchall()
        heads = [row[0] for row in alembic_rows]
        validation["checks"]["alembic_head"] = {
            "actual": heads,
            "expected": [EXPECTED_HEAD],
            "passed": heads == [EXPECTED_HEAD],
        }

        sqlite_table_set = {
            table for table in sqlite_tables(sqlite_conn) if table not in EXCLUDED_TABLES
        }
        pg_table_set = {
            table for table in sa.inspect(engine).get_table_names() if table not in EXCLUDED_TABLES
        }
        validation["checks"]["table_set"] = {
            "passed": sqlite_table_set == pg_table_set,
            "missing_in_postgres": sorted(sqlite_table_set - pg_table_set),
            "extra_in_postgres": sorted(pg_table_set - sqlite_table_set),
        }

        for table_name in sorted(sqlite_table_set & pg_table_set):
            pg_table = metadata.tables[table_name]
            column_lookup = {col.name: col for col in pg_table.c}
            columns = [col.name for col in pg_table.c]
            sqlite_count = sqlite_conn.execute(
                f'SELECT COUNT(*) FROM "{table_name}"'
            ).fetchone()[0]
            pg_count = pg_conn.execute(
                sa.text(f'SELECT COUNT(*) FROM "{table_name}"')
            ).scalar()
            validation["counts"][table_name] = {
                "sqlite": sqlite_count,
                "postgres": pg_count,
                "match": sqlite_count == pg_count,
            }
            pk_columns = list(pg_table.primary_key.columns)
            pk_names = [column.name for column in pk_columns]
            sqlite_checksum = table_checksum(
                sqlite_conn, table_name, columns, column_lookup, False, pk_names
            )
            pg_checksum = table_checksum(
                pg_conn, table_name, columns, column_lookup, True, pk_names
            )
            validation["checksums"][table_name] = {
                "sqlite": sqlite_checksum,
                "postgres": pg_checksum,
                "match": sqlite_checksum == pg_checksum,
            }

            if len(pk_columns) == 1 and isinstance(pk_columns[0].type, sa.Integer):
                pk_name = pk_columns[0].name
                sequence = pg_conn.execute(
                    sa.text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                    {"table_name": table_name, "column_name": pk_name},
                ).scalar()
                if sequence:
                    last_value, is_called = pg_conn.execute(
                        sa.text("SELECT last_value, is_called FROM " + sequence)
                    ).fetchone()
                    max_value = pg_conn.execute(
                        sa.text(f'SELECT MAX("{pk_name}") FROM "{table_name}"')
                    ).scalar()
                    validation["sequences"][table_name] = {
                        "sequence": sequence,
                        "last_value": last_value,
                        "is_called": is_called,
                        "max_key": max_value,
                        "passed": max_value is None or last_value >= max_value,
                    }

        hash_check = password_hash_check(sqlite_conn, pg_conn)
        validation["checks"]["password_hashes"] = hash_check

        fk_violations = sqlite_conn.execute("PRAGMA foreign_key_check").fetchall()
        validation["checks"]["sqlite_foreign_key_check"] = {
            "violations": len(fk_violations),
            "passed": not fk_violations,
        }

        validation["constraints"] = {
            "sqlite": sqlite_constraints(sqlite_conn),
            "postgres": pg_constraints(engine),
        }

    failed = []
    for name, result in validation["checks"].items():
        if not result.get("passed", False):
            failed.append(name)
    for table, result in validation["counts"].items():
        if not result["match"]:
            failed.append(f"count:{table}")
    for table, result in validation["checksums"].items():
        if not result["match"]:
            failed.append(f"checksum:{table}")
    for table, result in validation["sequences"].items():
        if not result["passed"]:
            failed.append(f"sequence:{table}")
    validation["failures"] = failed
    validation["passed"] = not failed

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "phase2_pg_validation.json"
    output_path.write_text(json.dumps(validation, indent=2) + "\n", encoding="utf-8")
    validation["record_path"] = str(output_path)
    return validation


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["load", "validate"])
    parser.add_argument("--sqlite", type=Path, default=DEFAULT_SQLITE)
    parser.add_argument("--pg-url", required=True)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    if args.action == "load":
        result = load(args.sqlite.resolve(), args.pg_url, args.output_dir.resolve())
        print(json.dumps(result, indent=2))
        return

    result = validate(args.sqlite.resolve(), args.pg_url, args.output_dir.resolve())
    summary = {
        "passed": result["passed"],
        "failures": result["failures"],
        "tables_validated": len(result["counts"]),
        "record_path": result["record_path"],
        "password_hashes_exact": result["checks"]["password_hashes"]["all_exact_matches"],
    }
    print(json.dumps(summary, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
