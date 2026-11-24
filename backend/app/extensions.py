"""Flask extensions are instantiated here and initialised in the app factory."""

from __future__ import annotations

import sqlite3

from flask_cors import CORS
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
cors = CORS()
mail = Mail()
login_manager = LoginManager()
login_manager.session_protection = "strong"


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Make SQLite honour the ON DELETE rules declared on every relationship.

    SQLite disables foreign keys by default. SQLAlchemy's ORM cascades alone are
    not enough when ``passive_deletes=True`` is used, so the pragma is applied
    to every physical connection (including the in-memory test database).
    """
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()
