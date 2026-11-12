"""Apply the ordered PostgreSQL SQL migration chain exactly once."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "backend" / "migrations"
MIGRATION_FILES = (
    "000_core_schema.sql",
    "001_recruiter_learning_snapshots.sql",
    "002_greenhouse_mappings.sql",
    "20261030_copilot_conversations.sql",
    "20261107_ats_resume_applications.sql",
    "20261107_resume_applications_lifecycle.sql",
    "20261108_saved_opportunities_without_resume.sql",
    "20261109_blind_candidate_references.sql",
    "20261110_user_role_audit.sql",
    "20261111_resume_custom_targets.sql",
    "20261112_resume_evidence_review.sql",
    "20261113_skill_gap_analysis.sql",
    "20261114_job_preferred_skills.sql",
    "20261115_recruiter_profile_consent.sql",
    "20261116_copilot_context_sources.sql",
    "20261117_auth_security_lifecycle.sql",
    "20261111_greenhouse_sync_metadata.sql",
)


def postgres_connection_url(database_url: str) -> str:
    url = make_url(database_url)
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Migrations require a PostgreSQL DATABASE_URL.")
    return url.set(drivername="postgresql").render_as_string(
        hide_password=False
    )


def validate_migration_target(
    database_name: str | None,
    allow_apply: str | None,
    expected_database: str | None,
) -> None:
    """Fail closed unless the operator explicitly confirms the exact database."""
    if allow_apply != "1":
        raise RuntimeError(
            "Migration execution is disabled by default. Set "
            "CAREERMATCH_MIGRATIONS_ALLOW_APPLY=1 only after reviewing the target."
        )
    if not expected_database or not expected_database.strip():
        raise RuntimeError(
            "Set CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE to the exact target database name."
        )
    if not database_name or database_name != expected_database:
        raise RuntimeError(
            "Migration target database does not match "
            "CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE."
        )


def _strip_transaction_wrappers(sql: str) -> str:
    """Let the runner own one transaction per migration and its ledger row."""
    return re.sub(r"(?im)^\s*(?:BEGIN|COMMIT)\s*;\s*$", "", sql)


def validate_migration_history(recorded_names: list[str]) -> None:
    """Accept only a contiguous prefix of the configured migration chain."""
    if len(recorded_names) != len(set(recorded_names)):
        raise RuntimeError("Migration history contains duplicate migration names.")
    if recorded_names != list(MIGRATION_FILES[: len(recorded_names)]):
        unknown = sorted(set(recorded_names) - set(MIGRATION_FILES))
        if unknown:
            raise RuntimeError(
                "Migration history contains unknown migrations: "
                + ", ".join(unknown[:5])
                + "."
            )
        raise RuntimeError(
            "Migration history is incomplete or out of order. Expected a contiguous "
            "prefix of the configured migration chain; stop and prepare a reviewed "
            "schema-adoption/reconciliation plan."
        )


def validate_untracked_schema(
    existing_tables: list[tuple[str, str]],
    recorded_migrations: list[tuple[str]],
) -> None:
    """Reject a fresh-chain install when application tables predate its ledger.

    A missing/empty ledger is not evidence that a database is empty. Existing
    tables require a separately reviewed baseline-adoption workflow; applying
    the fresh-database chain could otherwise collide with or alter legacy data.
    """
    if recorded_migrations:
        return
    if existing_tables:
        sample = ", ".join(f"{schema}.{table}" for schema, table in existing_tables[:10])
        suffix = " (additional tables omitted)" if len(existing_tables) > 10 else ""
        raise RuntimeError(
            "Refusing to initialize migration history on a database that already "
            "contains tables but has no recorded migrations. Existing tables: "
            f"{sample}{suffix}. Use a reviewed schema-adoption plan against a "
            "restored copy; do not run the fresh-database migration chain."
        )


def _existing_application_tables(connection: psycopg.Connection) -> list[tuple[str, str]]:
    """Return visible non-system base tables, excluding the migration ledger."""
    rows = connection.execute(
        """
        SELECT ns.nspname, cls.relname
        FROM pg_catalog.pg_class AS cls
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = cls.relnamespace
        WHERE cls.relkind IN ('r', 'p')
          AND ns.nspname NOT IN ('information_schema')
          AND ns.nspname NOT LIKE 'pg_%'
          AND NOT (ns.nspname = 'public' AND cls.relname = 'schema_migrations')
        ORDER BY ns.nspname, cls.relname
        """
    ).fetchall()
    return [(str(row[0]), str(row[1])) for row in rows]


def _recorded_migrations(connection: psycopg.Connection) -> list[tuple[str, str]]:
    """Read migration names and checksums in their recorded application order."""
    exists = connection.execute(
        "SELECT to_regclass('public.schema_migrations') IS NOT NULL"
    ).fetchone()[0]
    if not exists:
        return []
    return connection.execute(
        "SELECT migration_name, checksum FROM public.schema_migrations "
        "ORDER BY applied_at ASC, migration_name ASC"
    ).fetchall()


def apply_migrations(connection: psycopg.Connection) -> None:
    validate_migration_target(
        connection.info.dbname,
        os.getenv("CAREERMATCH_MIGRATIONS_ALLOW_APPLY"),
        os.getenv("CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE"),
    )

    # Inspect before creating the ledger: an empty/missing ledger on a populated
    # legacy database must never be mistaken for a fresh installation.
    existing_tables = _existing_application_tables(connection)
    recorded_migrations = _recorded_migrations(connection)
    validate_untracked_schema(existing_tables, [(row[0],) for row in recorded_migrations])
    validate_migration_history([row[0] for row in recorded_migrations])

    # Validate every previously applied checksum before applying anything new.
    for filename, recorded_checksum in recorded_migrations:
        sql = (MIGRATIONS / filename).read_text(encoding="utf-8")
        current_checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        if recorded_checksum != current_checksum:
            raise RuntimeError(
                f"Applied migration {filename} differs from its recorded checksum."
            )

    with connection.transaction():
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                migration_name VARCHAR(255) PRIMARY KEY,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    for filename in MIGRATION_FILES:
        sql = (MIGRATIONS / filename).read_text(encoding="utf-8")
        checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        with connection.transaction():
            applied_checksum = connection.execute(
                "SELECT checksum FROM schema_migrations WHERE migration_name = %s",
                (filename,),
            ).fetchone()
            if applied_checksum:
                if applied_checksum[0] != checksum:
                    raise RuntimeError(
                        f"Applied migration {filename} differs from its recorded checksum."
                    )
                print(f"SKIP {filename}")
                continue

            connection.execute(_strip_transaction_wrappers(sql), prepare=False)
            connection.execute(
                "INSERT INTO schema_migrations (migration_name, checksum) VALUES (%s, %s)",
                (filename, checksum),
            )
        print(f"APPLIED {filename}")


def main() -> None:
    load_dotenv(ROOT / ".env")
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured in the project root .env.")

    connection_url = postgres_connection_url(database_url)
    with psycopg.connect(connection_url, autocommit=True) as connection:
        apply_migrations(connection)


if __name__ == "__main__":
    main()
