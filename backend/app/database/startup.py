"""Fail-fast PostgreSQL schema and migration-provenance validation."""
from __future__ import annotations

from backend.app.database.reconciliation import read_database_state


class SchemaValidationError(RuntimeError):
    """The database schema or its migration provenance is incomplete."""


def validate_schema(engine) -> None:
    if engine.dialect.name != "postgresql":
        return

    from backend.scripts.migrate import core_migration_files

    migrations = core_migration_files()
    report = read_database_state(engine, migrations)
    unverified = [
        finding.version for finding in report.migrations
        if finding.state not in {"executed", "verified-existing"}
    ]
    problems = [
        f"{issue.code} {issue.object_name}: expected {issue.expected}, actual {issue.actual}"
        for issue in report.issues if issue.blocking
    ]
    if unverified:
        problems.append("migration provenance incomplete: " + ", ".join(unverified))
    if problems:
        raise SchemaValidationError(
            "PostgreSQL schema is not ready: "
            + "; ".join(problems)
            + ". Inspect with `python -m backend.scripts.migrate --status` or `--plan`; "
            "do not replay historical migrations over an existing database."
        )
