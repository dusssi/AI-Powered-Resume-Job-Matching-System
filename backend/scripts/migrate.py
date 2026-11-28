"""Read-only schema status/planning and guarded PostgreSQL migration commands."""
from __future__ import annotations

import argparse
from pathlib import Path
import os
import re
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database.reconciliation import (
    JSONB_COLUMNS,
    JSONB_REWRITE_MIGRATION,
    OPTIONAL_MIGRATIONS,
    SchemaReport,
    is_reviewed_workflow_fk_gap,
    read_database_state,
    inspect_schema,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")
MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"

LEDGER_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(255) PRIMARY KEY,
    checksum VARCHAR(64) NOT NULL,
    applied_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

RECONCILIATION_MIGRATION = "20261119_schema_reconciliation.sql"
LEGACY_MIGRATION_NAMES = {
    "000_baseline_core.sql",
    "001_recruiter_learning_snapshots.sql",
    "20261020_copilot_conversations.sql",
    "20261117_resume_versions.sql",
    "20261118_applications.sql",
}


def migration_files() -> list[Path]:
    return sorted(path for path in MIGRATIONS_DIR.glob("*.sql") if path.is_file())


def core_migration_files() -> list[Path]:
    return [path for path in migration_files() if path.name not in OPTIONAL_MIGRATIONS]


def normalise(sql: str) -> str:
    lines = []
    in_dollar_quote = False
    for line in sql.splitlines():
        if not in_dollar_quote and line.strip().upper() in {
            "BEGIN;", "COMMIT;", "BEGIN", "COMMIT", "START TRANSACTION;",
        }:
            pass
        else:
            lines.append(line)
        delimiters = re.findall(r"\$[A-Za-z_][A-Za-z_0-9]*\$|\$\$", line)
        if len(delimiters) % 2:
            in_dollar_quote = not in_dollar_quote
    return "\n".join(lines).strip()


def checksum(sql: str) -> str:
    from hashlib import sha256

    return sha256(normalise(sql).encode("utf-8")).hexdigest()


def _migration_sql(sql: str) -> str:
    """Escape psycopg's percent placeholders while preserving PostgreSQL format strings."""

    return normalise(sql).replace("%", "%%")


def normalize_postgres_url(database_url: str) -> str:
    url = make_url(database_url)
    if url.drivername.startswith("postgresql+"):
        url = url.set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


def _import_driver():
    try:
        import psycopg  # noqa: F401
    except ImportError:  # pragma: no cover - optional dependency
        sys.exit("A PostgreSQL driver is required: pip install 'psycopg[binary]'.")
    import psycopg
    return psycopg


def connect(database_url: str):
    normalized = normalize_postgres_url(database_url)
    if not normalized.startswith(("postgresql://", "postgres://")):
        sys.exit(
            "Refusing to run: this runner only migrates PostgreSQL. "
            "SQLite databases are created from SQLAlchemy metadata in tests."
        )
    psycopg = _import_driver()
    return psycopg.connect(normalized, autocommit=False)


def schema_migrations_exists(connection) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            )
            """
        )
        return bool(cursor.fetchone()[0])


def applied_versions(connection) -> dict[str, str]:
    if not schema_migrations_exists(connection):
        return {}
    with connection.cursor() as cursor:
        cursor.execute("SELECT version, checksum FROM schema_migrations")
        return {row[0]: row[1] for row in cursor.fetchall()}


def pending(connection, *, include_optional: bool = False) -> list[Path]:
    applied = applied_versions(connection)
    outstanding = []
    for path in migration_files():
        if path.name in OPTIONAL_MIGRATIONS and not include_optional:
            continue
        recorded = applied.get(path.name)
        if recorded is None:
            outstanding.append(path)
        elif recorded != checksum(path.read_text(encoding="utf-8")):
            raise RuntimeError(
                f"Refusing to continue: {path.name} changed after it was applied "
                f"(recorded {recorded[:12]}..., now "
                f"{checksum(path.read_text(encoding='utf-8'))[:12]}...). "
                "Add a new dated migration instead of editing an applied one."
            )
    return outstanding


def apply(connection, files: list[Path]) -> list[str]:
    """Compatibility helper applying the supplied files transactionally."""

    applied = []
    for path in files:
        sql = path.read_text(encoding="utf-8")
        try:
            with connection.cursor() as cursor:
                if not schema_migrations_exists(connection):
                    cursor.execute(LEDGER_DDL)
                cursor.execute(_migration_sql(sql))
                cursor.execute(
                    "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                    (path.name, checksum(sql)),
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        applied.append(path.name)
    return applied


def _engine(database_url: str):
    return create_engine(normalize_postgres_url(database_url), pool_pre_ping=True)


def _database_name(database_url: str) -> str:
    return make_url(database_url).database or ""


def _migration_file(name: str) -> Path:
    return MIGRATIONS_DIR / name


def _format_report(report: SchemaReport, *, include_issues: bool = True) -> None:
    print(
        "schema_migrations ledger: "
        + ("present" if "schema_migrations" in report.tables_present else "missing")
    )
    print(
        "schema_migration_verifications ledger: "
        + (
            "present"
            if "schema_migration_verifications" in report.tables_present
            else "missing"
        )
    )
    print("Migration state:")
    for finding in report.migrations:
        print(f"  {finding.version}: {finding.state}")
        for evidence in finding.evidence:
            print(f"    - {evidence}")
    executed = [
        finding.version for finding in report.migrations
        if finding.state == "executed"
    ]
    verified = [
        finding.version for finding in report.migrations
        if finding.state == "verified-existing"
    ]
    print("Executed migrations: " + (", ".join(executed) if executed else "none"))
    print("Verified-existing migrations: " + (", ".join(verified) if verified else "none"))
    if include_issues:
        if report.issues:
            print("Schema differences:")
            for issue in report.issues:
                level = "BLOCKING" if issue.blocking else "INFO"
                print(
                    f"  [{level}] {issue.code} {issue.object_name}: "
                    f"expected {issue.expected}; actual {issue.actual}"
                )
        else:
            print("Schema differences: none")
        if report.jsonb_cast_errors:
            print("JSONB cast preflight failures:")
            for issue in report.jsonb_cast_errors:
                print(f"  - {issue}")
        if report.constraint_violations:
            print("Check-constraint preflight:")
            for name, count in sorted(report.constraint_violations.items()):
                print(f"  {name}: {count} violating row(s)")
    print(f"Schema fingerprint: {report.fingerprint}")
    print(f"Schema ready: {'yes' if report.ready else 'no'}")


def _read_report(database_url: str) -> SchemaReport:
    engine = _engine(database_url)
    try:
        return read_database_state(engine, migration_files())
    finally:
        engine.dispose()


def _is_checksum_conflict(report: SchemaReport) -> bool:
    return any(item.state == "checksum-mismatch" for item in report.migrations)


def _app_tables() -> set[str]:
    from backend.app.database.connection import Base
    import backend.app.models  # noqa: F401

    return set(Base.metadata.tables)


def _has_application_schema(report: SchemaReport) -> bool:
    return bool(_app_tables() & report.tables_present)


def _jsonb_rewrite_required(report: SchemaReport) -> bool:
    target_columns = set(JSONB_COLUMNS)
    return any(
        issue.code == "type_mismatch"
        and tuple(issue.object_name.split(".", 1)) in target_columns
        and issue.actual == "json"
        for issue in report.issues
    )


def _unsupported_reconciliation_issues(report: SchemaReport) -> list[str]:
    allowed = {
        "missing_verification_ledger",
        "missing_or_incompatible_default",
        "missing_or_incompatible_check",
        "nullability_mismatch",
        "type_mismatch",
        "constraint_data_violation",
        "jsonb_cast_preflight_failed",
    }
    unsupported = []
    for issue in report.issues:
        if (
            issue.code == "missing_column"
            and issue.object_name in {
                "job_postings.details",
                "applications.resume_version_id",
            }
        ):
            continue
        if (
            issue.code == "nullability_mismatch"
            and issue.object_name == "job_postings.details"
            and issue.expected == "not nullable"
            and issue.actual == "nullable"
        ):
            continue
        if is_reviewed_workflow_fk_gap(issue):
            continue
        if issue.code == "missing_table" and issue.object_name in {"rate_limit_buckets", "browser_sessions"}:
            continue
        if issue.code not in allowed:
            unsupported.append(f"{issue.code}:{issue.object_name}")
            continue
        if issue.code == "nullability_mismatch" and issue.object_name != "learning_items.resource_type":
            unsupported.append(f"{issue.code}:{issue.object_name}")
        if issue.code == "type_mismatch" and tuple(
            issue.object_name.split(".", 1)
        ) not in set(JSONB_COLUMNS):
            unsupported.append(f"{issue.code}:{issue.object_name}")
    return unsupported


def _insert_ledger_entry(connection, path: Path) -> None:
    connection.execute(
        text("""
            INSERT INTO schema_migrations (version, checksum)
            VALUES (:version, :checksum)
            ON CONFLICT (version) DO NOTHING
        """),
        {"version": path.name, "checksum": checksum(path.read_text(encoding="utf-8"))},
    )
    stored = connection.execute(
        text("SELECT checksum FROM schema_migrations WHERE version = :version"),
        {"version": path.name},
    ).scalar_one()
    expected = checksum(path.read_text(encoding="utf-8"))
    if stored != expected:
        raise RuntimeError(f"Recorded checksum conflict for {path.name}.")


def _run_fresh_migrations(database_url: str, files: list[Path]) -> list[str]:
    engine = _engine(database_url)
    applied = []
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(LEDGER_DDL)
            for path in files:
                connection.exec_driver_sql(
                    _migration_sql(path.read_text(encoding="utf-8"))
                )
                _insert_ledger_entry(connection, path)
                applied.append(path.name)
            report = inspect_schema(engine, connection=connection)
            if not report.ready:
                summary = "; ".join(
                    f"{issue.code} {issue.object_name} "
                    f"(expected {issue.expected}, actual {issue.actual})"
                    for issue in report.issues if issue.blocking
                )
                raise RuntimeError(
                    "Post-migration schema verification failed; transaction rolled back: "
                    + summary
                )
        return applied
    finally:
        engine.dispose()


def _run_existing_reconciliation(
    database_url: str,
    report: SchemaReport,
    *,
    allow_jsonb_rewrite: bool,
    verified_by: str | None,
) -> list[str]:
    missing_tables = sorted(_app_tables() - report.tables_present - {"rate_limit_buckets", "browser_sessions"})
    if missing_tables:
        raise RuntimeError(
            "Existing-schema reconciliation requires all core tables; missing: "
            + ", ".join(missing_tables)
        )
    if report.constraint_violations and any(report.constraint_violations.values()):
        raise RuntimeError(
            "Reconciliation refused: preflight found rows violating proposed checks."
        )
    if report.jsonb_cast_errors:
        raise RuntimeError(
            "Reconciliation refused: JSONB cast preflight failed for "
            + ", ".join(report.jsonb_cast_errors)
        )
    unsupported = _unsupported_reconciliation_issues(report)
    if unsupported:
        raise RuntimeError(
            "Reconciliation refused because schema drift is outside the reviewed "
            "additive migration: " + ", ".join(sorted(set(unsupported)))
        )
    if _jsonb_rewrite_required(report) and not allow_jsonb_rewrite:
        raise RuntimeError(
            "JSON-to-JSONB rewrites are required. Re-run only after separate "
            "maintenance approval with --allow-jsonb-rewrite."
        )

    engine = _engine(database_url)
    applied: list[str] = []
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(LEDGER_DDL)
            for name in (RECONCILIATION_MIGRATION, JSONB_REWRITE_MIGRATION,
                         "20261122_shared_rate_limits.sql", "20261123_browser_sessions.sql",
                         "20261125_candidate_application_workflow.sql"):
                path = _migration_file(name)
                connection.exec_driver_sql(
                    _migration_sql(path.read_text(encoding="utf-8"))
                )
                _insert_ledger_entry(connection, path)
                applied.append(name)

            verified_report = inspect_schema(engine, connection=connection)
            if not verified_report.ready:
                summary = "; ".join(
                    f"{issue.code} {issue.object_name} "
                    f"(expected {issue.expected}, actual {issue.actual})"
                    for issue in verified_report.issues if issue.blocking
                )
                raise RuntimeError(
                    "Post-reconciliation verification failed; transaction rolled back: "
                    + summary
                )

            if verified_by is None:
                verified_by = connection.execute(
                    text("SELECT current_user")
                ).scalar_one()
            fingerprint = verified_report.fingerprint
            for name in sorted(LEGACY_MIGRATION_NAMES):
                path = _migration_file(name)
                digest = checksum(path.read_text(encoding="utf-8"))
                recorded = connection.execute(
                    text("SELECT checksum FROM schema_migrations WHERE version = :version"),
                    {"version": name},
                ).scalar_one_or_none()
                if recorded is not None:
                    if recorded != digest:
                        raise RuntimeError(
                            f"Recorded checksum conflict for {name}; no verification written."
                        )
                    continue
                connection.execute(
                    text("""
                        INSERT INTO schema_migration_verifications
                            (version, checksum, schema_fingerprint, verified_by)
                        VALUES (:version, :checksum, :fingerprint, :verified_by)
                        ON CONFLICT (version, checksum, schema_fingerprint) DO NOTHING
                    """),
                    {
                        "version": name,
                        "checksum": digest,
                        "fingerprint": fingerprint,
                        "verified_by": verified_by,
                    },
                )
        return applied
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--status", action="store_true", help="inspect current state read-only")
    modes.add_argument("--plan", action="store_true", help="show schema differences and operations read-only")
    modes.add_argument("--apply", action="store_true", help="apply migrations to a fresh or ledgered database")
    modes.add_argument("--reconcile", action="store_true", help="reconcile an existing populated schema")
    parser.add_argument(
        "--allow-non-test", action="store_true",
        help="required for writes unless the database name contains 'test'",
    )
    parser.add_argument(
        "--confirm-existing-schema", action="store_true",
        help="explicitly confirm a reviewed existing-schema reconciliation",
    )
    parser.add_argument(
        "--allow-jsonb-rewrite", action="store_true",
        help="approve JSON-to-JSONB table rewrites for this invocation",
    )
    parser.add_argument(
        "--verified-by", default=os.getenv("MIGRATION_VERIFIED_BY"),
        help="operator identity stored with verified-existing provenance",
    )
    args = parser.parse_args(argv)
    mode = "status" if not (args.status or args.plan or args.apply or args.reconcile) else (
        "status" if args.status else "plan" if args.plan else "apply" if args.apply else "reconcile"
    )
    if not args.database_url:
        parser.error("Provide --database-url or set DATABASE_URL.")
    if args.allow_jsonb_rewrite and mode not in {"apply", "reconcile"}:
        parser.error("--allow-jsonb-rewrite is only valid with --apply or --reconcile.")
    database_name = _database_name(args.database_url)
    if mode in {"apply", "reconcile"} and database_name.lower() == "resume_match":
        print("Refusing write operation against the protected resume_match database.")
        return 2
    if mode == "reconcile" and not args.confirm_existing_schema:
        print("Refusing reconciliation without --confirm-existing-schema.")
        return 2
    if mode in {"apply", "reconcile"} and not args.allow_non_test and "test" not in database_name.lower():
        print(
            "Refusing database changes outside an isolated test database. "
            "Use --allow-non-test only after a separately approved maintenance plan."
        )
        return 2

    try:
        report = _read_report(args.database_url)
        if mode in {"status", "plan"}:
            _format_report(report)
            if mode == "plan":
                print("Planned operations:")
                if report.issues:
                    for issue in report.issues:
                        if issue.code == "missing_or_incompatible_default":
                            print(f"  - set default on {issue.object_name}")
                        elif issue.code == "missing_or_incompatible_check":
                            print(f"  - add and validate check {issue.object_name}")
                        elif issue.object_name == "learning_items.resource_type":
                            print("  - relax learning_items.resource_type nullability")
                        elif issue.code == "type_mismatch" and tuple(
                            issue.object_name.split(".", 1)
                        ) in set(JSONB_COLUMNS):
                            gate = " [JSONB rewrite approval required]"
                            print(f"  - convert {issue.object_name} from JSON to JSONB{gate}")
                        elif issue.code not in {"missing_verification_ledger"}:
                            print(f"  - resolve {issue.code} on {issue.object_name}")
                else:
                    print("  - none")
            return 2 if _is_checksum_conflict(report) else 0

        if _is_checksum_conflict(report):
            print("Refusing: migration checksum mismatch.")
            _format_report(report)
            return 2

        if mode == "reconcile":
            if not _has_application_schema(report):
                print("Refusing reconciliation: no existing application schema was found.")
                return 2
            applied = _run_existing_reconciliation(
                args.database_url,
                report,
                allow_jsonb_rewrite=args.allow_jsonb_rewrite,
                verified_by=args.verified_by,
            )
            print("Applied reconciliation migrations: " + ", ".join(applied))
            final_report = _read_report(args.database_url)
            _format_report(final_report)
            if not final_report.ready:
                return 2
            return 0

        applied_map = {}
        engine = _engine(args.database_url)
        try:
            inspector = inspect(engine)
            tables = set(inspector.get_table_names(schema="public"))
            if "schema_migrations" in tables:
                with engine.connect() as connection:
                    applied_map = dict(connection.execute(text(
                        "SELECT version, checksum FROM schema_migrations"
                    )).all())
        finally:
            engine.dispose()

        files = [
            path for path in core_migration_files()
            if path.name not in applied_map
        ]
        for path in core_migration_files():
            recorded = applied_map.get(path.name)
            if recorded is not None and recorded != checksum(path.read_text(encoding="utf-8")):
                print(f"Refusing: checksum mismatch for {path.name}.")
                return 2

        old_history_pending = [
            path.name for path in files
            if path.name in LEGACY_MIGRATION_NAMES
        ]
        if _has_application_schema(report) and old_history_pending:
            print(
                "Refusing to replay historical migrations over an existing schema: "
                + ", ".join(old_history_pending)
                + ". Use --plan; existing databases require reviewed --reconcile."
            )
            return 2
        if _jsonb_rewrite_required(report) and not args.allow_jsonb_rewrite:
            print("Refusing JSON-to-JSONB rewrite without --allow-jsonb-rewrite.")
            return 2
        if not files:
            _format_report(report)
            return 0 if report.ready else 2
        applied = _run_fresh_migrations(args.database_url, files)
        print("Applied migrations: " + ", ".join(applied))
        final_report = _read_report(args.database_url)
        _format_report(final_report)
        return 0 if final_report.ready else 2
    except (RuntimeError, ValueError, SQLAlchemyError) as exc:
        print(f"Migration operation failed: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
