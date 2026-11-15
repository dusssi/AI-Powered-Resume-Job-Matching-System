"""Fail-fast PostgreSQL schema validation.

SQLite test databases build their schema from SQLAlchemy metadata, so they are
skipped. A PostgreSQL deployment must be migrated first with
``python -m backend.scripts.migrate --apply``; the application never migrates
itself and never creates tables in production when ``AUTO_CREATE_SCHEMA`` is
unset.
"""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import inspect


class SchemaValidationError(RuntimeError):
    """The database schema does not match what this build expects."""


def migration_directory() -> Path:
    return Path(__file__).resolve().parents[2] / "migrations"


def validate_schema(engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    if os.getenv("SKIP_SCHEMA_VALIDATION", "").lower() == "true":
        return

    from .connection import Base
    import backend.app.models  # noqa: F401 - import side effect registers mappers

    expected = set(Base.metadata.tables)
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    problems: list[str] = []

    missing = sorted(expected - existing)
    if missing:
        problems.append(
            "missing tables: " + ", ".join(missing)
        )

    if "schema_migrations" in existing:
        from sqlalchemy import text

        with engine.connect() as connection:
            applied = {
                row[0]
                for row in connection.execute(text("SELECT version FROM schema_migrations"))
            }
        pending = sorted(
            path.name for path in migration_directory().glob("*.sql")
            if path.name not in applied
        )
        if pending:
            problems.append("unapplied migrations: " + ", ".join(pending))
    else:
        problems.append("missing schema_migrations ledger")

    if problems:
        raise SchemaValidationError(
            "PostgreSQL schema is not ready: "
            + "; ".join(problems)
            + ". Run `python -m backend.scripts.migrate --apply` in a maintenance "
            "window, or set SKIP_SCHEMA_VALIDATION=true only for diagnostics."
        )
