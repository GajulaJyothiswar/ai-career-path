"""Local PostgreSQL server helper for the Phase 2 migration rehearsal.

This helper only manages an isolated PostgreSQL cluster under the approved temp
directory. It never touches the application's SQLite database.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

DEFAULT_BIN_DIR = Path(
    "C:/Users/gajul/AppData/Local/Temp/opencode/phase2_postgres/pgsql/bin"
)
DEFAULT_PGDATA = Path("C:/Users/gajul/AppData/Local/Temp/opencode/phase2_pgdata")
DEFAULT_LOG = Path("C:/Users/gajul/AppData/Local/Temp/opencode/phase2_pgdata/postgresql.log")
DEFAULT_PORT = 5432
DEFAULT_USER = "postgres"
DEFAULT_HOST = "127.0.0.1"


def run(binary: Path, args: list[str]) -> str:
    if not binary.exists():
        raise SystemExit(f"PostgreSQL binary not found: {binary}")
    result = subprocess.run(
        [str(binary), *args],
        check=True,
        text=True,
        capture_output=True,
    )
    return (result.stdout + result.stderr).strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["version", "init", "start", "stop", "status", "createdb", "dump", "restore"])
    parser.add_argument("--bin-dir", type=Path, default=DEFAULT_BIN_DIR)
    parser.add_argument("--pgdata", type=Path, default=DEFAULT_PGDATA)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--user", default=DEFAULT_USER)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--database")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()

    binary_dir = args.bin_dir.resolve()
    pgdata = args.pgdata.resolve()

    if args.action == "version":
        print(run(binary_dir / "postgres.exe", ["--version"]))
        print(run(binary_dir / "pg_dump.exe", ["--version"]))
        print(run(binary_dir / "pg_restore.exe", ["--version"]))
        return

    if args.action == "init":
        if (pgdata / "PG_VERSION").exists():
            print(f"Cluster already initialized: {pgdata}")
            return
        pgdata.parent.mkdir(parents=True, exist_ok=True)
        print(
            run(
                binary_dir / "initdb.exe",
                [
                    "-D",
                    str(pgdata),
                    "-U",
                    args.user,
                    "--auth=trust",
                    "--encoding=UTF8",
                    "--no-instructions",
                ],
            )
        )
        return

    if args.action in {"start", "stop", "status"}:
        pg_ctl = binary_dir / "pg_ctl.exe"
        if args.action == "start":
            args.log.parent.mkdir(parents=True, exist_ok=True)
            print(
                run(
                    pg_ctl,
                    [
                        "-D",
                        str(pgdata),
                        "-l",
                        str(args.log),
                        "-o",
                        f"-h {args.host} -p {args.port}",
                        "start",
                    ],
                )
            )
        elif args.action == "stop":
            print(run(pg_ctl, ["-D", str(pgdata), "-m", "fast", "stop"]))
        else:
            print(run(pg_ctl, ["-D", str(pgdata), "status"]))
        return

    if not args.database:
        raise SystemExit(f"--database is required for {args.action}")

    connection = [
        "-h",
        args.host,
        "-p",
        str(args.port),
        "-U",
        args.user,
    ]

    if args.action == "createdb":
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", args.database):
            raise SystemExit(f"Invalid rehearsal database name: {args.database}")
        exists = run(
            binary_dir / "psql.exe",
            [
                *connection,
                "-d",
                "postgres",
                "-tAc",
                f"SELECT 1 FROM pg_database WHERE datname = '{args.database}'",
            ],
        )
        if exists.strip() == "1":
            print(f"Database already exists: {args.database}")
            return
        print(
            run(
                binary_dir / "createdb.exe",
                [*connection, args.database],
            )
        )
        return

    if not args.file:
        raise SystemExit(f"--file is required for {args.action}")
    dump_file = args.file.resolve()
    dump_file.parent.mkdir(parents=True, exist_ok=True)

    if args.action == "dump":
        print(
            run(
                binary_dir / "pg_dump.exe",
                [*connection, "--format=custom", "--no-owner", "--no-privileges", "--file", str(dump_file), args.database],
            )
        )
        return

    print(
        run(
            binary_dir / "pg_restore.exe",
            [
                *connection,
                "--clean",
                "--if-exists",
                "--no-owner",
                "--no-privileges",
                "--dbname",
                args.database,
                str(dump_file),
            ],
        )
    )


if __name__ == "__main__":
    main()
