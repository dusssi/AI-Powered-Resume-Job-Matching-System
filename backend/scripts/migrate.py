"""Ordered, checksummed PostgreSQL migration runner.

The application never migrates a database at startup. This script is the only
way schema changes are applied, and it refuses to touch anything unless the
target is PostgreSQL and the operator passes ``--apply``.

    python -m backend.scripts.migrate --status            # what is pending?
    python -m backend.scripts.migrate --apply             # apply pending files
    python -m backend.scripts.migrate --apply --database-url postgresql://...

Behaviour:

* files run in filename order (``000_``, ``001_``, ... ``2026...``);
* each file runs inside its own transaction together with its ledger row;
* ``schema_migrations`` records version, SHA-256 checksum and timestamp;
* re-running is a no-op, and a changed checksum aborts instead of guessing;
* ``BEGIN``/``COMMIT`` lines inside a file are stripped so nesting cannot
  commit half a migration.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import os
import sys

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"

LEDGER_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(255) PRIMARY KEY,
    checksum VARCHAR(64) NOT NULL,
    applied_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def migration_files() -> list[Path]:
    return sorted(
        path for path in MIGRATIONS_DIR.glob("*.sql")
        if path.is_file()
    )


def normalise(sql: str) -> str:
    lines = []
    for line in sql.splitlines():
        stripped = line.strip().upper()
        if stripped in {"BEGIN;", "COMMIT;", "BEGIN", "COMMIT", "START TRANSACTION;"}:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def checksum(sql: str) -> str:
    return sha256(normalise(sql).encode("utf-8")).hexdigest()


def _import_driver():
    try:
        import psycopg  # noqa: F401
    except ImportError:  # pragma: no cover - optional dependency
        try:
            import psycopg2  # noqa: F401
        except ImportError:
            sys.exit(
                "A PostgreSQL driver is required: pip install 'psycopg[binary]'."
            )
    import psycopg
    return psycopg


def connect(database_url: str):
    if not database_url.startswith(("postgresql://", "postgres://")):
        sys.exit(
            "Refusing to run: this runner only migrates PostgreSQL. "
            "SQLite databases are created from SQLAlchemy metadata in tests."
        )
    psycopg = _import_driver()
    connection = psycopg.connect(database_url, autocommit=False)
    return connection


def applied_versions(connection) -> dict[str, str]:
    with connection.cursor() as cursor:
        cursor.execute(LEDGER_DDL)
        connection.commit()
        cursor.execute("SELECT version, checksum FROM schema_migrations")
        return {row[0]: row[1] for row in cursor.fetchall()}


def pending(connection) -> list[Path]:
    applied = applied_versions(connection)
    outstanding = []
    for path in migration_files():
        sql = path.read_text()
        recorded = applied.get(path.name)
        if recorded is None:
            outstanding.append(path)
        elif recorded != checksum(sql):
            sys.exit(
                f"Refusing to continue: {path.name} changed after it was applied "
                f"(recorded {recorded[:12]}..., now {checksum(sql)[:12]}...). "
                "Add a new dated migration instead of editing an applied one."
            )
    return outstanding


def apply(connection, files: list[Path]) -> list[str]:
    applied = []
    for path in files:
        sql = path.read_text()
        with connection.cursor() as cursor:
            cursor.execute(normalise(sql))
            cursor.execute(
                "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                (path.name, checksum(sql)),
            )
        connection.commit()
        applied.append(path.name)
    return applied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    parser.add_argument("--status", action="store_true", help="show pending migrations")
    parser.add_argument("--apply", action="store_true", help="apply pending migrations")
    parser.add_argument(
        "--allow-non-test", action="store_true",
        help="required for anything that is not an obviously isolated database",
    )
    args = parser.parse_args(argv)

    if not args.database_url:
        parser.error("Provide --database-url or set DATABASE_URL.")
    connection = connect(args.database_url)
    try:
        outstanding = pending(connection)
        if args.status or not args.apply:
            if outstanding:
                print("Pending migrations:")
                for path in outstanding:
                    print(f"  {path.name}")
            else:
                print("Database is up to date.")
            return 0
        if not outstanding:
            print("Database is up to date.")
            return 0
        if not args.allow_non_test and "test" not in args.database_url:
            print(
                "Refusing to apply migrations outside an obviously isolated database "
                f"({len(outstanding)} pending). Re-run with --allow-non-test after "
                "taking a backup and getting approval."
            )
            return 2
        for name in apply(connection, outstanding):
            print(f"applied {name}")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
