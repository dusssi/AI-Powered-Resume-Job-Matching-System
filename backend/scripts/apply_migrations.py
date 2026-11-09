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
    return re.sub(r"(?im)^\\s*(?:BEGIN|COMMIT)\\s*;\\s*$", "", sql)


def apply_migrations(connection: psycopg.Connection) -> None:
    validate_migration_target(
        connection.info.dbname,
        os.getenv("CAREERMATCH_MIGRATIONS_ALLOW_APPLY"),
        os.getenv("CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE"),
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
