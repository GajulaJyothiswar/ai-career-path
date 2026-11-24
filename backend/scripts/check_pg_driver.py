"""Verify psycopg and SQLAlchemy PostgreSQL connectivity.

The script prints driver metadata and a successful ``SELECT 1`` result. It does
not print the database password.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import sqlalchemy as sa


def _value(value, *args):
    return value(*args) if callable(value) else value


def normalise_url(url: str) -> str:
    """Accept SQLAlchemy URLs and plain libpq-style PostgreSQL URLs."""

    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--url",
        default=os.environ.get("DATABASE_URL"),
        help="SQLAlchemy PostgreSQL URL. Defaults to DATABASE_URL.",
    )
    args = parser.parse_args()

    if not args.url:
        raise SystemExit("Provide --url or set DATABASE_URL.")

    url = normalise_url(args.url)
    if not url.startswith("postgresql+psycopg://"):
        raise SystemExit("Driver check requires a postgresql+psycopg:// URL.")

    import psycopg

    engine = sa.create_engine(url, future=True)
    libpq_version = _value(getattr(psycopg.pq, "version", None))
    result = {
        "python": sys.version.split()[0],
        "psycopg_version": psycopg.__version__,
        "psycopg_impl": psycopg.pq.__impl__,
        "libpq_version": libpq_version,
        "libpq_version_pretty": _value(
            getattr(psycopg.pq, "version_pretty", None), libpq_version
        ),
        "database": engine.url.database,
        "host": engine.url.host,
        "port": engine.url.port,
        "user": engine.url.username,
    }

    with engine.connect() as connection:
        result["select_1"] = connection.execute(sa.text("SELECT 1")).scalar()
        result["server_version"] = connection.execute(
            sa.text("SHOW server_version")
        ).scalar()

    result["passed"] = result["select_1"] == 1
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
