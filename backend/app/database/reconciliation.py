"""Read-only comparison of PostgreSQL schema state with ORM and migrations."""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import ast
import json
import re
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    inspect,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError

OPTIONAL_MIGRATIONS = frozenset({"002_greenhouse_mappings.sql"})
JSONB_REWRITE_MIGRATION = "20261120_jsonb_reconciliation.sql"

JSONB_COLUMNS = (
    ("candidate_profiles", "preferred_domains"),
    ("candidate_profiles", "preferred_roles"),
    ("candidate_profiles", "preferred_locations"),
    ("candidate_profiles", "preferred_work_modes"),
    ("job_postings", "required_skills"),
    ("job_postings", "details"),
    ("jobs", "required_skills"),
    ("matched_jobs", "matched_skills"),
    ("profile_projects", "skills"),
    ("resume_versions", "content"),
    ("resumes", "skills"),
)

SERVER_DEFAULTS = {
    ("users", "role"): "'candidate'",
    ("job_postings", "required_skills"): "'[]'",
    ("job_postings", "details"): "'{}'",
    ("job_postings", "is_blind"): "false",
    ("job_postings", "is_active"): "true",
    ("matched_jobs", "matched_skills"): "'[]'",
    ("shortlists", "status"): "'new'",
    ("learning_items", "status"): "'saved'",
    ("copilot_messages", "tool_calls_used"): "0",
    ("copilot_messages", "context_sources"): "'[]'",
    ("resume_versions", "approval_status"): "'draft'",
    ("resume_versions", "review_confirmed"): "false",
    ("resume_versions", "created_at"): "current_timestamp",
    ("applications", "status"): "'submitted'",
    ("applications", "notes"): "''",
    ("applications", "status_history"): "'[]'",
    ("applications", "created_at"): "current_timestamp",
    ("applications", "updated_at"): "current_timestamp",
}

MIGRATION_TABLES = {
    "000_baseline_core.sql": None,
    "001_recruiter_learning_snapshots.sql": {
        "users", "matched_jobs", "job_postings", "shortlists", "learning_items",
    },
    "002_greenhouse_mappings.sql": {
        "greenhouse_record_mappings", "greenhouse_application_mappings",
    },
    "20261020_copilot_conversations.sql": {
        "copilot_conversations", "copilot_messages",
    },
    "20261117_resume_versions.sql": {"resume_versions"},
    "20261118_applications.sql": {"applications"},
    "20261122_shared_rate_limits.sql": {"rate_limit_buckets"},
    "20261123_browser_sessions.sql": {"browser_sessions"},
    "20261125_candidate_application_workflow.sql": {
        "job_postings", "applications",
    },
    "20261119_schema_reconciliation.sql": {"schema_migration_verifications"},
    JSONB_REWRITE_MIGRATION: {table for table, _ in JSONB_COLUMNS},
}

MIGRATION_DEFAULTS = {
    "001_recruiter_learning_snapshots.sql": {
        ("users", "role"),
        ("job_postings", "required_skills"),
        ("job_postings", "is_blind"),
        ("job_postings", "is_active"),
        ("matched_jobs", "matched_skills"),
        ("shortlists", "status"),
        ("learning_items", "status"),
    },
    "20261020_copilot_conversations.sql": {
        ("copilot_messages", "tool_calls_used"),
        ("copilot_messages", "context_sources"),
    },
    "20261117_resume_versions.sql": {
        ("resume_versions", "approval_status"),
        ("resume_versions", "review_confirmed"),
        ("resume_versions", "created_at"),
    },
    "20261118_applications.sql": {
        ("applications", "status"),
        ("applications", "notes"),
        ("applications", "status_history"),
        ("applications", "created_at"),
        ("applications", "updated_at"),
    },
    "20261119_schema_reconciliation.sql": set(SERVER_DEFAULTS),
    "20261125_candidate_application_workflow.sql": {
        ("job_postings", "details"),
    },
}

MIGRATION_CHECKS = {
    "20261020_copilot_conversations.sql": {
        ("copilot_messages", "ck_copilot_messages_role"),
        ("copilot_messages", "ck_copilot_messages_tool_calls_nonnegative"),
    },
    "20261117_resume_versions.sql": {
        ("resume_versions", "ck_resume_versions_positive"),
    },
    "20261119_schema_reconciliation.sql": {
        ("copilot_messages", "ck_copilot_messages_role"),
        ("copilot_messages", "ck_copilot_messages_tool_calls_nonnegative"),
        ("resume_versions", "ck_resume_versions_positive"),
    },
}

EXPECTED_CHECK_FRAGMENTS = {
    ("copilot_messages", "ck_copilot_messages_role"): (
        "role", "'user'", "'assistant'",
    ),
    ("copilot_messages", "ck_copilot_messages_tool_calls_nonnegative"): (
        "tool_calls_used", ">=", "0",
    ),
    ("resume_versions", "ck_resume_versions_positive"): (
        "version_number", ">", "0",
    ),
}


@dataclass(frozen=True)
class SchemaIssue:
    code: str
    object_name: str
    expected: str
    actual: str
    blocking: bool = True


_WORKFLOW_RESUME_VERSION_FK = (
    ("resume_version_id",),
    "resume_versions",
    ("id",),
    "RESTRICT",
)


def is_reviewed_workflow_fk_gap(issue: SchemaIssue) -> bool:
    if issue.code != "foreign_key_mismatch" or issue.object_name != "applications":
        return False
    try:
        expected = set(ast.literal_eval(issue.expected))
        actual = set(ast.literal_eval(issue.actual))
    except (ValueError, SyntaxError):
        return False
    return (
        expected - actual == {_WORKFLOW_RESUME_VERSION_FK}
        and actual.issubset(expected)
    )


@dataclass(frozen=True)
class MigrationFinding:
    version: str
    state: str
    checksum: str
    evidence: tuple[str, ...] = ()


@dataclass
class SchemaReport:
    issues: list[SchemaIssue] = field(default_factory=list)
    migrations: list[MigrationFinding] = field(default_factory=list)
    fingerprint: str = ""
    tables_present: set[str] = field(default_factory=set)
    jsonb_cast_errors: list[str] = field(default_factory=list)
    constraint_violations: dict[str, int] = field(default_factory=dict)

    @property
    def ready(self) -> bool:
        return not any(issue.blocking for issue in self.issues)


def _type_signature(value: Any) -> str:
    if isinstance(value, JSONB):
        return "jsonb"
    if isinstance(value, JSON):
        return "json"
    if isinstance(value, Text):
        return "text"
    if isinstance(value, String):
        return f"varchar({value.length})" if value.length else "varchar"
    if isinstance(value, Boolean):
        return "boolean"
    if isinstance(value, SmallInteger):
        return "smallint"
    if isinstance(value, BigInteger):
        return "bigint"
    if isinstance(value, Integer):
        return "integer"
    if isinstance(value, DateTime):
        return "timestamp with time zone" if value.timezone else "timestamp without time zone"
    if isinstance(value, Date):
        return "date"
    if isinstance(value, Numeric):
        return f"numeric({value.precision},{value.scale})" if value.precision is not None else "numeric"
    if isinstance(value, Float):
        return "real" if value.precision is not None and value.precision <= 24 else "double precision"
    return str(value).lower()


def _normalise_default(value: str | None) -> str | None:
    if value is None:
        return None
    result = value.strip().lower()
    result = re.sub(
        r"::(?:character varying|varchar|text|jsonb|timestamp without time zone)",
        "",
        result,
    )
    while result.startswith("(") and result.endswith(")"):
        result = result[1:-1].strip()
    return re.sub(r"\s+", "", result)


def _normalise_check(value: str) -> str:
    result = value.lower()
    result = re.sub(r"::(?:character varying|varchar|text|text\[\])", "", result)
    result = re.sub(r"\s+", "", result)
    return result.replace('"', "")


def _check_matches(name: str, expression: str) -> bool:
    actual = _normalise_check(expression)
    if name == "ck_application_exactly_one_target":
        return all(
            fragment in actual
            for fragment in ("job_posting_id", "external_job_id", "isnotnull")
        ) and ("<>" in actual or "!=" in actual)
    if name in {"ck_application_status", "ck_resume_version_approval_status"}:
        literals = (
            ("'saved'", "'submitted'", "'in_review'", "'assessment'", "'interview'",
             "'rejected'", "'offer'", "'withdrawn'")
            if name == "ck_application_status"
            else ("'draft'", "'approved'")
        )
        column = "status" if name == "ck_application_status" else "approval_status"
        return (
            column in actual
            and all(literal in actual for literal in literals)
            and ("any" in actual or "in(" in actual)
        )
    if name == "ck_copilot_messages_role":
        return (
            "role" in actual
            and "'user'" in actual
            and "'assistant'" in actual
            and ("any" in actual or "in(" in actual)
        )
    if name == "ck_copilot_messages_tool_calls_nonnegative":
        return "tool_calls_used" in actual and ">=" in actual and "0" in actual
    if name == "ck_resume_versions_positive":
        return "version_number" in actual and ">" in actual and ">=" not in actual and "0" in actual
    return False


def _quote(engine, name: str) -> str:
    return engine.dialect.identifier_preparer.quote(name)


def _orm_issues(engine, inspector, tables: set[str]) -> tuple[list[SchemaIssue], dict[str, Any]]:
    from .connection import Base
    import backend.app.models  # noqa: F401 - register every mapper

    issues: list[SchemaIssue] = []
    snapshot: dict[str, Any] = {"tables": {}}
    for table_name, table in sorted(Base.metadata.tables.items()):
        if table_name not in tables:
            issues.append(SchemaIssue("missing_table", table_name, "present", "missing"))
            continue

        columns = {
            column["name"]: column
            for column in inspector.get_columns(table_name, schema="public")
        }
        table_snapshot: dict[str, Any] = {"columns": {}, "indexes": [], "constraints": []}
        for column in table.columns:
            live = columns.get(column.name)
            object_name = f"{table_name}.{column.name}"
            if live is None:
                issues.append(SchemaIssue("missing_column", object_name, "present", "missing"))
                continue
            expected_type = _type_signature(
                column.type.dialect_impl(engine.dialect)
                if isinstance(column.type, JSON)
                else column.type
            )
            actual_type = _type_signature(live["type"])
            if expected_type != actual_type:
                issues.append(SchemaIssue("type_mismatch", object_name, expected_type, actual_type))
            if bool(column.nullable) != bool(live["nullable"]):
                issues.append(SchemaIssue(
                    "nullability_mismatch", object_name,
                    "nullable" if column.nullable else "not null",
                    "nullable" if live["nullable"] else "not null",
                ))
            table_snapshot["columns"][column.name] = {
                "type": actual_type,
                "nullable": bool(live["nullable"]),
                "default": _normalise_default(live.get("default")),
            }

        for extra in sorted(set(columns) - set(table.columns.keys())):
            issues.append(SchemaIssue(
                "extra_column", f"{table_name}.{extra}", "not present in ORM",
                "present", blocking=False,
            ))

        actual_indexes = {
            item["name"]: (
                tuple(item.get("column_names") or ()),
                bool(item.get("unique")),
            )
            for item in inspector.get_indexes(table_name, schema="public")
        }
        for index in sorted(table.indexes, key=lambda item: item.name or ""):
            expected = (tuple(column.name for column in index.columns), bool(index.unique))
            actual = actual_indexes.get(index.name)
            if actual != expected:
                issues.append(SchemaIssue(
                    "index_mismatch", f"{table_name}.{index.name}",
                    repr(expected), repr(actual),
                ))
        table_snapshot["indexes"] = sorted(
            (name, columns, unique) for name, (columns, unique) in actual_indexes.items()
        )

        primary = inspector.get_pk_constraint(table_name, schema="public")
        expected_primary = tuple(column.name for column in table.primary_key.columns)
        actual_primary = tuple(primary.get("constrained_columns") or ())
        if actual_primary != expected_primary:
            issues.append(SchemaIssue(
                "primary_key_mismatch", table_name, repr(expected_primary), repr(actual_primary),
            ))

        expected_unique = {
            tuple(column.name for column in constraint.columns)
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        actual_unique = {
            tuple(item.get("column_names") or ())
            for item in inspector.get_unique_constraints(table_name, schema="public")
        }
        if expected_unique != actual_unique:
            issues.append(SchemaIssue(
                "unique_constraint_mismatch", table_name,
                repr(sorted(expected_unique)), repr(sorted(actual_unique)),
            ))

        def fk_signature(columns_, target_table, target_columns, ondelete):
            return (tuple(columns_), target_table, tuple(target_columns), (ondelete or "").upper())

        expected_fks = set()
        for constraint in table.foreign_key_constraints:
            elements = list(constraint.elements)
            if elements:
                expected_fks.add(fk_signature(
                    [element.parent.name for element in elements],
                    elements[0].column.table.name,
                    [element.column.name for element in elements],
                    constraint.ondelete,
                ))
        actual_fks = {
            fk_signature(
                item.get("constrained_columns") or (),
                item.get("referred_table"),
                item.get("referred_columns") or (),
                (item.get("options") or {}).get("ondelete"),
            )
            for item in inspector.get_foreign_keys(table_name, schema="public")
        }
        if expected_fks != actual_fks:
            issues.append(SchemaIssue(
                "foreign_key_mismatch", table_name,
                repr(sorted(expected_fks)), repr(sorted(actual_fks)),
            ))

        expected_checks = {
            constraint.name: _normalise_check(str(constraint.sqltext))
            for constraint in table.constraints
            if constraint.__class__.__name__ == "CheckConstraint" and constraint.name
        }
        actual_checks = {
            item.get("name"): _normalise_check(item.get("sqltext", ""))
            for item in inspector.get_check_constraints(table_name, schema="public")
        }
        for name, expression in expected_checks.items():
            actual = actual_checks.get(name)
            if actual is None or not _check_matches(name, actual):
                issues.append(SchemaIssue(
                    "check_constraint_mismatch", f"{table_name}.{name}",
                    expression, actual or "missing",
                ))
        table_snapshot["constraints"] = {
            "primary": actual_primary,
            "unique": sorted(actual_unique),
            "foreign_keys": sorted(actual_fks),
            "checks": sorted(actual_checks.items()),
        }
        snapshot["tables"][table_name] = table_snapshot
    return issues, snapshot


def _migration_contract_issues(inspector, tables: set[str]) -> list[SchemaIssue]:
    issues: list[SchemaIssue] = []
    columns_by_table: dict[str, dict[str, dict[str, Any]]] = {}
    for table_name in {table for table, _ in SERVER_DEFAULTS} | {"learning_items"}:
        if table_name in tables:
            columns_by_table[table_name] = {
                item["name"]: item
                for item in inspector.get_columns(table_name, schema="public")
            }

    for (table_name, column_name), expected in SERVER_DEFAULTS.items():
        column = columns_by_table.get(table_name, {}).get(column_name)
        if column is None:
            continue
        actual = _normalise_default(column.get("default"))
        if actual != _normalise_default(expected):
            issues.append(SchemaIssue(
                "missing_or_incompatible_default",
                f"{table_name}.{column_name}",
                expected,
                str(column.get("default")),
            ))



    for table_name, constraint_name in sorted({
        constraint for constraints in MIGRATION_CHECKS.values()
        for constraint in constraints
    }):
        if table_name not in tables:
            continue
        checks = {
            item.get("name"): item.get("sqltext", "")
            for item in inspector.get_check_constraints(table_name, schema="public")
        }
        expression = checks.get(constraint_name)
        fragments = EXPECTED_CHECK_FRAGMENTS[(table_name, constraint_name)]
        valid = expression is not None
        if valid:
            normalised = _normalise_check(expression)
            valid = all(fragment.replace(" ", "") in normalised for fragment in fragments)
            if constraint_name == "ck_copilot_messages_role":
                valid = valid and ("any" in normalised or "in(" in normalised)
            elif constraint_name == "ck_copilot_messages_tool_calls_nonnegative":
                valid = valid and ">=" in normalised
            else:
                valid = valid and ">" in normalised and ">=" not in normalised
        if not valid:
            issues.append(SchemaIssue(
                "missing_or_incompatible_check",
                f"{table_name}.{constraint_name}",
                repr(fragments),
                expression or "missing",
            ))
    return issues


def _sequence_issues(engine, connection, inspector, tables: set[str]) -> tuple[list[SchemaIssue], dict[str, str]]:
    from .connection import Base

    issues: list[SchemaIssue] = []
    sequences: dict[str, str] = {}
    for table_name, table in sorted(Base.metadata.tables.items()):
        if table_name not in tables:
            continue
        id_column = table.columns.get("id")
        if id_column is None or not id_column.primary_key:
            continue
        live_type = inspector.get_columns(table_name, schema="public")
        live_id = next((column for column in live_type if column["name"] == "id"), None)
        if live_id is None:
            continue
        if not isinstance(id_column.type, (SmallInteger, Integer, BigInteger)):
            continue
        sequence = connection.execute(
            text("SELECT pg_get_serial_sequence(:table_name, 'id')"),
            {"table_name": f"public.{table_name}"},
        ).scalar_one_or_none()
        if not sequence:
            issues.append(SchemaIssue(
                "missing_id_sequence", f"{table_name}.id", "owned sequence", "missing",
            ))
            continue
        sequences[table_name] = sequence
        parts = sequence.split(".")
        quoted_sequence = ".".join(
            engine.dialect.identifier_preparer.quote(part.strip('"'))
            for part in parts
        )
        savepoint = connection.begin_nested()
        try:
            last_value, is_called = connection.exec_driver_sql(
                f"SELECT last_value, is_called FROM {quoted_sequence}"
            ).one()
            max_id = connection.execute(
                text(f"SELECT max(id) FROM {_quote(engine, table_name)}")
            ).scalar_one()
        except SQLAlchemyError as exc:
            savepoint.rollback()
            issues.append(SchemaIssue(
                "sequence_unreadable", f"{table_name}.id",
                "readable attached sequence", type(exc).__name__,
            ))
            continue
        else:
            savepoint.commit()
        sequence_ahead = (
            max_id is None
            or (last_value >= max_id if is_called else last_value > max_id)
        )
        if not sequence_ahead:
            issues.append(SchemaIssue(
                "sequence_behind_data", f"{table_name}.id",
                f"sequence value > {max_id}", str(last_value),
            ))
    return issues, sequences


def inspect_schema(engine, *, run_preflights: bool = True, connection=None) -> SchemaReport:
    """Inspect PostgreSQL state without executing DDL or DML."""

    if engine.dialect.name != "postgresql":
        raise ValueError("Schema reconciliation inspection requires PostgreSQL.")

    report = SchemaReport()
    snapshot: dict[str, Any] = {}
    owns_connection = connection is None
    if owns_connection:
        connection = engine.connect()
    try:
        if owns_connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        try:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names(schema="public"))
            report.tables_present = tables
            orm_issues, snapshot = _orm_issues(engine, inspector, tables)
            report.issues.extend(orm_issues)
            report.issues.extend(_migration_contract_issues(inspector, tables))
            if "schema_migration_verifications" not in tables:
                report.issues.append(SchemaIssue(
                    "missing_verification_ledger",
                    "schema_migration_verifications",
                    "present",
                    "missing",
                ))
            sequence_issues, sequences = _sequence_issues(
                engine, connection, inspector, tables,
            )
            report.issues.extend(sequence_issues)
            snapshot["sequences"] = sequences

            if run_preflights:
                for table_name, column_name in JSONB_COLUMNS:
                    if table_name not in tables:
                        continue
                    column = next(
                        (
                            item for item in inspector.get_columns(table_name, schema="public")
                            if item["name"] == column_name
                        ),
                        None,
                    )
                    if column is None or _type_signature(column["type"]) != "json":
                        continue
                    statement = (
                        f"SELECT count({_quote(engine, column_name)}::jsonb) "
                        f"FROM {_quote(engine, table_name)} "
                        f"WHERE {_quote(engine, column_name)} IS NOT NULL"
                    )
                    savepoint = connection.begin_nested()
                    try:
                        connection.exec_driver_sql(statement).scalar_one()
                    except SQLAlchemyError as exc:
                        savepoint.rollback()
                        report.jsonb_cast_errors.append(
                            f"{table_name}.{column_name}: {type(exc).__name__}"
                        )
                    else:
                        savepoint.commit()
                for table_name, constraint_name in EXPECTED_CHECK_FRAGMENTS:
                    if table_name not in tables:
                        continue
                    table_columns = {
                        item["name"] for item in inspector.get_columns(
                            table_name, schema="public",
                        )
                    }
                    if constraint_name == "ck_copilot_messages_role":
                        if "role" not in table_columns:
                            continue
                        predicate = "role NOT IN ('user', 'assistant')"
                    elif constraint_name == "ck_copilot_messages_tool_calls_nonnegative":
                        if "tool_calls_used" not in table_columns:
                            continue
                        predicate = "tool_calls_used < 0"
                    else:
                        if "version_number" not in table_columns:
                            continue
                        predicate = "version_number <= 0"
                    table_sql = _quote(engine, table_name)
                    count = connection.exec_driver_sql(
                        f"SELECT count(*) FROM {table_sql} WHERE {predicate}"
                    ).scalar_one()
                    report.constraint_violations[constraint_name] = int(count)
            if owns_connection:
                connection.rollback()
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
    finally:
        if owns_connection:
            connection.close()

    fingerprint_input = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), default=str)
    report.fingerprint = sha256(fingerprint_input.encode("utf-8")).hexdigest()
    for cast_error in report.jsonb_cast_errors:
        report.issues.append(SchemaIssue(
            "jsonb_cast_preflight_failed", cast_error,
            "all non-null values cast to JSONB", "cast failed",
        ))
    for name, count in report.constraint_violations.items():
        if count:
            report.issues.append(SchemaIssue(
                "constraint_data_violation", name, "zero invalid rows", str(count),
            ))
    return report


def classify_migrations(
    report: SchemaReport,
    migration_paths: list,
    executed: dict[str, str],
    verifications: dict[tuple[str, str], str],
) -> list[MigrationFinding]:
    """Classify schema effects and preserve execution/verification provenance."""

    by_name = {path.name: path for path in migration_paths}
    issues_by_table: dict[str, list[SchemaIssue]] = {}
    for issue in report.issues:
        table_name = issue.object_name.split(".", 1)[0]
        issues_by_table.setdefault(table_name, []).append(issue)

    findings: list[MigrationFinding] = []
    for name, path in by_name.items():
        from backend.scripts.migrate import checksum as migration_checksum

        digest = migration_checksum(path.read_text(encoding="utf-8"))
        if name in OPTIONAL_MIGRATIONS and name not in executed:
            findings.append(MigrationFinding(name, "optional-excluded", digest))
            continue
        recorded = executed.get(name)
        verification_checksums = {
            checksum for version, checksum in verifications if version == name
        }
        if (
            (recorded is not None and recorded != digest)
            or (verification_checksums and digest not in verification_checksums)
        ):
            findings.append(MigrationFinding(name, "checksum-mismatch", digest))
            continue

        tables = MIGRATION_TABLES.get(name)
        if tables is None:
            scoped_issues = list(report.issues)
        else:
            scoped_issues = [
                issue for table_name in tables
                for issue in issues_by_table.get(table_name, [])
            ]
        if name == "000_baseline_core.sql":
            scoped_issues = [
                issue for issue in report.issues
                if issue.code in {
                    "missing_table",
                    "missing_column",
                    "extra_column",
                    "type_mismatch",
                    "nullability_mismatch",
                    "index_mismatch",
                    "primary_key_mismatch",
                    "unique_constraint_mismatch",
                    "foreign_key_mismatch",
                    "check_constraint_mismatch",
                    "missing_id_sequence",
                    "sequence_unreadable",
                    "sequence_behind_data",
                }
            ]
        elif name == "20261119_schema_reconciliation.sql":
            scoped_issues = [
                issue for issue in report.issues
                if issue.code in {
                    "missing_verification_ledger",
                    "missing_or_incompatible_default",
                    "missing_or_incompatible_check",
                    "constraint_data_violation",
                }
                or issue.object_name == "learning_items.resource_type"
            ]
        elif name == JSONB_REWRITE_MIGRATION:
            scoped_issues = [
                issue for issue in report.issues
                if issue.code in {"type_mismatch", "jsonb_cast_preflight_failed"}
                and tuple(issue.object_name.split(".", 1)) in JSONB_COLUMNS
            ]
        elif name == "20261125_candidate_application_workflow.sql":
            scoped_issues = [
                issue for issue in report.issues
                if (
                    issue.code == "missing_column"
                    and issue.object_name in {
                        "job_postings.details",
                        "applications.resume_version_id",
                    }
                )
                or is_reviewed_workflow_fk_gap(issue)
                or (
                    issue.code == "missing_or_incompatible_default"
                    and issue.object_name == "job_postings.details"
                )
                or (
                    issue.code == "nullability_mismatch"
                    and issue.object_name == "job_postings.details"
                    and issue.expected == "not nullable"
                    and issue.actual == "nullable"
                )
            ]
        if name in MIGRATION_DEFAULTS:
            scoped_issues.extend(
                issue for issue in report.issues
                if issue.code == "missing_or_incompatible_default"
                and tuple(issue.object_name.split(".", 1)) in MIGRATION_DEFAULTS[name]
            )
        if name in MIGRATION_CHECKS:
            scoped_issues.extend(
                issue for issue in report.issues
                if issue.code == "missing_or_incompatible_check"
                and tuple(issue.object_name.split(".", 1)) in MIGRATION_CHECKS[name]
            )
        if scoped_issues:
            if name == "000_baseline_core.sql":
                from .connection import Base
                import backend.app.models  # noqa: F401

                present = bool(set(Base.metadata.tables) & report.tables_present)
            elif name == "20261119_schema_reconciliation.sql":
                from .connection import Base
                import backend.app.models  # noqa: F401

                present = bool(set(Base.metadata.tables) & report.tables_present)
            else:
                present = bool(tables and tables & report.tables_present)
            state = "partially-reflected" if present else "missing"
            findings.append(MigrationFinding(
                name, state, digest,
                tuple(sorted({issue.object_name for issue in scoped_issues})),
            ))
            continue

        if recorded == digest:
            findings.append(MigrationFinding(name, "executed", digest))
            continue
        verified_fingerprint = verifications.get((name, digest))
        if verified_fingerprint == report.fingerprint:
            findings.append(MigrationFinding(name, "verified-existing", digest))
        else:
            findings.append(MigrationFinding(name, "present-unverified", digest))
    return findings


def load_provenance(engine) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    """Load applied and verified-existing records using read-only queries."""

    executed: dict[str, str] = {}
    verifications: dict[tuple[str, str], str] = {}
    with engine.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        try:
            inspector = inspect(connection)
            tables = set(inspector.get_table_names(schema="public"))
            if "schema_migrations" in tables:
                executed = dict(connection.execute(text(
                    "SELECT version, checksum FROM schema_migrations"
                )).all())
            if "schema_migration_verifications" in tables:
                verifications = {
                    (version, checksum): fingerprint
                    for version, checksum, fingerprint in connection.execute(text(
                        """
                        SELECT version, checksum, schema_fingerprint
                        FROM schema_migration_verifications
                        ORDER BY verified_at
                        """
                    )).all()
                }
            connection.rollback()
        except Exception:
            connection.rollback()
            raise
    return executed, verifications


def read_database_state(engine, migration_paths: list) -> SchemaReport:
    report = inspect_schema(engine)
    executed, verifications = load_provenance(engine)
    report.migrations = classify_migrations(
        report, migration_paths, executed, verifications,
    )
    return report
