"""Read-only PostgreSQL schema and migration-ledger audit.

The utility inspects catalog metadata only. It never reads application rows or
executes DDL/DML. Configure POSTGRES_AUDIT_URL explicitly; DATABASE_URL is
intentionally not used as a fallback.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = ROOT / "backend" / "migrations"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_migrations import MIGRATION_FILES  # noqa: E402


def migration_checksums(migrations_dir: Path = MIGRATIONS_DIR) -> dict[str, str]:
    """Return SHA-256 checksums for the ordered migration files on disk."""
    checksums: dict[str, str] = {}
    for filename in MIGRATION_FILES:
        path = migrations_dir / filename
        if path.is_file():
            checksums[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    return checksums


def compare_migration_checksums(
    local_checksums: dict[str, str], ledger_rows: list[dict[str, Any]]
) -> dict[str, list[str]]:
    """Compare local migration files with recorded database checksums."""
    recorded = {str(row["migration_name"]): str(row["checksum"]).strip() for row in ledger_rows}
    return {
        "matching": sorted(
            name for name, checksum in recorded.items()
            if local_checksums.get(name) == checksum
        ),
        "missing_from_database": sorted(set(local_checksums) - set(recorded)),
        "unknown_to_local_chain": sorted(set(recorded) - set(local_checksums)),
        "checksum_mismatch": sorted(
            name for name in set(local_checksums) & set(recorded)
            if local_checksums[name] != recorded[name]
        ),
    }


def get_audit_database_url(environ: dict[str, str] | None = None) -> str:
    """Require the dedicated audit URL; never reuse application credentials."""
    source = os.environ if environ is None else environ
    database_url = source.get("POSTGRES_AUDIT_URL")
    if not database_url:
        raise RuntimeError(
            "POSTGRES_AUDIT_URL is required. The utility will not fall back to DATABASE_URL."
        )
    return database_url


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def collect_schema_report(connection: psycopg.Connection) -> dict[str, Any]:
    """Collect catalog metadata inside an explicitly read-only transaction."""
    with connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        read_only = connection.execute(
            "SHOW transaction_read_only"
        ).fetchone()["transaction_read_only"]
        if str(read_only).lower() not in {"on", "true", "1"}:
            raise RuntimeError("PostgreSQL did not confirm a read-only transaction.")

        identity = connection.execute(
            """
            SELECT current_database() AS database,
                   current_user AS database_user,
                   current_setting('server_version') AS server_version,
                   current_setting('transaction_read_only') AS transaction_read_only
            """
        ).fetchone()

        schemas = connection.execute(
            """
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name NOT IN ('information_schema')
              AND schema_name NOT LIKE 'pg_%'
            ORDER BY schema_name
            """
        ).fetchall()

        tables = connection.execute(
            """
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('information_schema')
              AND table_schema NOT LIKE 'pg_%'
            ORDER BY table_schema, table_name
            """
        ).fetchall()

        columns = connection.execute(
            """
            SELECT table_schema, table_name, ordinal_position, column_name,
                   data_type, udt_name, is_nullable, column_default,
                   is_identity, identity_generation
            FROM information_schema.columns
            WHERE table_schema NOT IN ('information_schema')
              AND table_schema NOT LIKE 'pg_%'
            ORDER BY table_schema, table_name, ordinal_position
            """
        ).fetchall()

        constraints = connection.execute(
            """
            SELECT ns.nspname AS table_schema,
                   tbl.relname AS table_name,
                   con.conname AS constraint_name,
                   CASE con.contype
                       WHEN 'p' THEN 'primary_key'
                       WHEN 'u' THEN 'unique'
                       WHEN 'f' THEN 'foreign_key'
                       WHEN 'c' THEN 'check'
                       WHEN 'x' THEN 'exclusion'
                       ELSE con.contype::text
                   END AS constraint_type,
                   pg_get_constraintdef(con.oid, true) AS definition,
                   con.convalidated AS validated,
                   con.condeferrable AS deferrable,
                   con.condeferred AS initially_deferred
            FROM pg_constraint con
            JOIN pg_class tbl ON tbl.oid = con.conrelid
            JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
            WHERE ns.nspname NOT IN ('information_schema')
              AND ns.nspname NOT LIKE 'pg_%'
            ORDER BY ns.nspname, tbl.relname, con.conname
            """
        ).fetchall()

        foreign_keys = connection.execute(
            """
            SELECT ns.nspname AS table_schema,
                   tbl.relname AS table_name,
                   con.conname AS constraint_name,
                   pg_get_constraintdef(con.oid, true) AS definition
            FROM pg_constraint con
            JOIN pg_class tbl ON tbl.oid = con.conrelid
            JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
            WHERE con.contype = 'f'
              AND ns.nspname NOT IN ('information_schema')
              AND ns.nspname NOT LIKE 'pg_%'
            ORDER BY ns.nspname, tbl.relname, con.conname
            """
        ).fetchall()

        indexes = connection.execute(
            """
            SELECT schemaname AS table_schema, tablename AS table_name,
                   indexname, indexdef
            FROM pg_indexes
            WHERE schemaname NOT IN ('information_schema')
              AND schemaname NOT LIKE 'pg_%'
            ORDER BY schemaname, tablename, indexname
            """
        ).fetchall()

        ledger_exists = connection.execute(
            "SELECT to_regclass('public.schema_migrations') IS NOT NULL AS ledger_exists"
        ).fetchone()["ledger_exists"]
        ledger_rows: list[dict[str, Any]] = []
        if ledger_exists:
            ledger_rows = connection.execute(
                """
                SELECT migration_name, checksum, applied_at
                FROM public.schema_migrations
                ORDER BY migration_name
                """
            ).fetchall()

        local = migration_checksums()
        return {
            "audit_mode": "read_only_catalog_metadata",
            "database": dict(identity),
            "schemas": schemas,
            "tables": tables,
            "columns": columns,
            "constraints": constraints,
            "foreign_keys": foreign_keys,
            "indexes": indexes,
            "migration_ledger": {
                "exists": bool(ledger_exists),
                "rows": ledger_rows,
                "local_comparison": compare_migration_checksums(local, ledger_rows),
                "local_migration_files_missing": sorted(set(MIGRATION_FILES) - set(local)),
            },
            "limitations": [
                "No application table row contents were queried.",
                "No schema or data changes were performed.",
                "This report is a metadata snapshot, not approval to apply migrations.",
                "Catalog visibility depends on the connected role's privileges; missing entries may indicate insufficient permissions.",
            ],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional local JSON output path. Defaults to standard output.",
    )
    args = parser.parse_args()

    try:
        database_url = get_audit_database_url()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc

    # The server-side default and transaction-level setting both enforce read-only mode.
    with psycopg.connect(
        database_url,
        autocommit=False,
        options="-c default_transaction_read_only=on",
        row_factory=dict_row,
    ) as connection:
        report = collect_schema_report(connection)

    rendered = json.dumps(report, indent=2, default=_json_default) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Read-only schema audit written to {args.output}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
