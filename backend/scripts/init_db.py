"""Create all database tables from the SQLAlchemy models.

This is the simplest reliable schema-initialisation path for a fresh local install.
For schema changes after the first release, prefer Flask-Migrate revisions.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402


def main() -> None:
    app = create_app()
    with app.app_context():
        db.create_all()
        print(f"Database initialised: {app.config['SQLALCHEMY_DATABASE_URI']}")
        print(f"Tables: {len(db.metadata.tables)}")


if __name__ == "__main__":
    main()
