"""Flask extensions are instantiated here and initialised in the app factory."""

from __future__ import annotations

import sqlite3

from flask import has_request_context, session
from flask_cors import CORS
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
cors = CORS()
mail = Mail()
login_manager = LoginManager()
login_manager.session_protection = "strong"


@event.listens_for(Engine, "begin")
def apply_tenant_rls_context(connection) -> None:
    """Bind authenticated tenant attributes to every PostgreSQL transaction.

    Settings are transaction-local so a commit or rollback cannot leak context
    into the next transaction on a pooled connection. Request values come only
    from the signed Flask session; client headers are never read here.
    """
    if connection.dialect.name != "postgresql" or not has_request_context():
        return

    user_id = session.get("_user_id")
    institution_id = session.get("active_institution_id")
    values = {
        "app.current_user_id": str(user_id) if user_id is not None else "",
        "app.current_tenant_id": str(institution_id) if institution_id is not None else "",
        "app.is_authenticated": "true" if user_id is not None else "false",
    }
    for name, value in values.items():
        connection.execute(
            text("SELECT set_config(:name, :value, true)"),
            {"name": name, "value": value},
        )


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
