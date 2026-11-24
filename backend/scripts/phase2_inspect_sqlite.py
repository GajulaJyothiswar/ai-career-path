"""Inspect the SQLite demo database for Phase 2 migration planning.

Password hashes are classified by algorithm and length only; hash values and
salts are never printed or written to the inspection record.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = BACKEND_DIR / "instance" / "career_path.db"
DEFAULT_OUTPUT_DIR = Path(
    "C:/Users/gajul/AppData/Local/Temp/opencode/phase2_backups"
)


def connect_read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def table_names(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def inspect_table(connection: sqlite3.Connection, table: str) -> dict:
    columns = []
    for row in connection.execute(f'PRAGMA table_info("{table}")'):
        columns.append(
            {
                "cid": row[0],
                "name": row[1],
                "type": row[2],
                "not_null": bool(row[3]),
                "default": row[4],
                "primary_key_position": row[5],
            }
        )

    foreign_keys = []
    for row in connection.execute(f'PRAGMA foreign_key_list("{table}")'):
        foreign_keys.append(
            {
                "id": row[0],
                "seq": row[1],
                "table": row[2],
                "from": row[3],
                "to": row[4],
                "on_update": row[5],
                "on_delete": row[6],
                "match": row[7],
            }
        )

    indexes = []
    for row in connection.execute(f'PRAGMA index_list("{table}")'):
        index_name = row[1]
        indexes.append(
            {
                "name": index_name,
                "unique": bool(row[2]),
                "origin": row[3],
                "partial": bool(row[4]),
                "columns": [
                    {"seqno": item[0], "cid": item[1], "name": item[2]}
                    for item in connection.execute(f'PRAGMA index_info("{index_name}")')
                ],
            }
        )

    ddl = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()[0]

    count = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    pk_columns = [column["name"] for column in columns if column["primary_key_position"]]
    max_pk = None
    if len(pk_columns) == 1 and count:
        pk = pk_columns[0]
        max_pk = connection.execute(
            f'SELECT MAX("{pk}") FROM "{table}"'
        ).fetchone()[0]

    return {
        "columns": columns,
        "primary_key": pk_columns,
        "foreign_keys": foreign_keys,
        "indexes": indexes,
        "ddl": ddl,
        "row_count": count,
        "max_single_primary_key": max_pk,
    }


def classify_password_hashes(connection: sqlite3.Connection) -> dict:
    rows = connection.execute(
        "SELECT id, password_hash FROM users ORDER BY id"
    ).fetchall()
    summaries = []
    for user_id, value in rows:
        if not isinstance(value, str) or not value:
            summaries.append({"user_id": user_id, "status": "missing"})
            continue
        parts = value.split("$", 3)
        summaries.append(
            {
                "user_id": user_id,
                "status": "present",
                "method_prefix": parts[0] or None,
                "part_count": len(parts),
                "total_length": len(value),
                "salt_length": len(parts[1]) if len(parts) > 1 else None,
                "digest_length": len(parts[2]) if len(parts) > 2 else None,
            }
        )
    return {
        "user_count": len(rows),
        "all_present": all(item["status"] == "present" for item in summaries),
        "methods": sorted(
            {item.get("method_prefix") for item in summaries if item.get("method_prefix")}
        ),
        "summaries": summaries,
    }


def write_markdown(report: dict, output_dir: Path) -> Path:
    lines = [
        "# Phase 2 SQLite inspection record",
        "",
        f"- Inspected at: `{report['inspected_at_utc']}`",
        f"- Source: `{report['source_path']}`",
        f"- Tables: **{report['table_count']}**",
        f"- Total rows: **{report['total_rows']}**",
        f"- Integrity check: **{report['integrity_check']}**",
        f"- Foreign-key violations: **{len(report['foreign_key_violations'])}**",
        "",
        "## Table inventory",
        "",
        "| Table | Rows | Primary key | Max single PK | FKs | Indexes | Columns |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for table, details in report["tables"].items():
        lines.append(
            f"| `{table}` | {details['row_count']} | "
            f"{', '.join(details['primary_key']) or '-'} | "
            f"{details['max_single_primary_key'] if details['max_single_primary_key'] is not None else '-'} | "
            f"{len(details['foreign_keys'])} | {len(details['indexes'])} | {len(details['columns'])} |"
        )

    lines.extend(
        [
            "",
            "## Password hash classification",
            "",
            f"- Users inspected: **{report['password_hashes']['user_count']}**",
            f"- All hashes present: **{report['password_hashes']['all_present']}**",
            f"- Algorithms: **{', '.join(report['password_hashes']['methods']) or '-'}**",
            "- Hash values and salts were never printed or exported.",
            "",
            "## Focus relationships",
            "",
        ]
    )
    for table, foreign_keys in report["focus_relationships"].items():
        if not foreign_keys:
            lines.append(f"- `{table}`: no outgoing foreign keys")
            continue
        targets = ", ".join(
            f"`{fk['from']}` -> `{fk['table']}.{fk['to']}` "
            f"(ON DELETE {fk['on_delete']})"
            for fk in foreign_keys
        )
        lines.append(f"- `{table}`: {targets}")

    lines.extend(
        [
            "",
            "## Focus table DDL (constraints and indexes are preserved in the JSON record)",
            "",
        ]
    )
    for table in report["focus_relationships"]:
        if table in report["tables"]:
            lines.extend(
                [
                    f"### `{table}`",
                    "",
                    "```sql",
                    report["tables"][table]["ddl"],
                    "```",
                    "",
                ]
            )

    path = output_dir / "sqlite_inspection.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def inspect(source: Path, output_dir: Path) -> dict:
    connection = connect_read_only(source)
    try:
        tables = {
            table: inspect_table(connection, table) for table in table_names(connection)
        }
        password_hashes = classify_password_hashes(connection)
        foreign_key_check = connection.execute("PRAGMA foreign_key_check").fetchall()
        integrity_check = connection.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        connection.close()

    focus_tables = [
        "users",
        "student_profiles",
        "counsellor_profiles",
        "careers",
        "courses",
        "education_pathways",
        "learning_resources",
        "student_counsellor_assignments",
        "recommendations",
        "skill_gap_reports",
        "learning_roadmaps",
    ]
    relationships = {
        table: tables[table]["foreign_keys"]
        for table in focus_tables
        if table in tables
    }

    report = {
        "inspected_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_path": str(source),
        "table_count": len(tables),
        "total_rows": sum(table["row_count"] for table in tables.values()),
        "integrity_check": integrity_check,
        "foreign_key_violations": [list(row) for row in foreign_key_check],
        "tables": tables,
        "focus_relationships": relationships,
        "password_hashes": password_hashes,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "sqlite_inspection.json"
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path = write_markdown(report, output_dir)
    report["inspection_record"] = str(output_path)
    report["markdown_record"] = str(markdown_path)
    return report


def main() -> None:
    source = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_SOURCE
    output_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else DEFAULT_OUTPUT_DIR
    report = inspect(source, output_dir)

    print(f"Inspection record: {report['inspection_record']}")
    print(f"Tables: {report['table_count']} | Total rows: {report['total_rows']}")
    print(f"Integrity: {report['integrity_check']}")
    print(f"FK violations: {len(report['foreign_key_violations'])}")
    print("Row counts:")
    for table, details in report["tables"].items():
        print(f"  {table}: {details['row_count']} (max PK: {details['max_single_primary_key']})")
    print("Password hashes:")
    print(json.dumps(report["password_hashes"], indent=2))
    print("Focus relationships:")
    print(json.dumps(report["focus_relationships"], indent=2))


if __name__ == "__main__":
    main()
