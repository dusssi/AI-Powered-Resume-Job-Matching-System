"""Fail-closed tests for explicit migration target confirmation."""

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from apply_migrations import (  # noqa: E402
    _strip_transaction_wrappers,
    validate_migration_target,
)


def test_migrations_require_explicit_operator_opt_in():
    with pytest.raises(RuntimeError, match="disabled by default"):
        validate_migration_target("resume_match", None, "resume_match")


def test_migrations_require_an_expected_database_name():
    with pytest.raises(RuntimeError, match="EXPECTED_DATABASE"):
        validate_migration_target("resume_match", "1", None)


def test_migrations_reject_a_database_name_mismatch():
    with pytest.raises(RuntimeError, match="does not match"):
        validate_migration_target("production", "1", "resume_match")


def test_migrations_accept_only_the_explicitly_confirmed_database():
    validate_migration_target("resume_match", "1", "resume_match")


def test_migrations_reject_missing_database_identity():
    with pytest.raises(RuntimeError, match="does not match"):
        validate_migration_target(None, "1", "resume_match")


def test_transaction_wrappers_are_removed_for_runner_owned_atomicity():
    sql = "-- header\nBEGIN;\nCREATE TABLE sample (id INTEGER);\nCOMMIT;\n"
    normalized = _strip_transaction_wrappers(sql)
    assert "BEGIN;" not in normalized
    assert "COMMIT;" not in normalized
    assert "CREATE TABLE sample" in normalized


def test_transaction_wrapper_removal_does_not_touch_dollar_quoted_body():
    sql = """DO $migration$
BEGIN
    PERFORM 1;
END
$migration$;
"""
    assert _strip_transaction_wrappers(sql) == sql


def test_untracked_existing_schema_is_rejected_without_migration_history():
    from apply_migrations import validate_untracked_schema

    with pytest.raises(RuntimeError, match="already contains tables"):
        validate_untracked_schema([("public", "users"), ("public", "resumes")], [])


def test_empty_database_can_initialize_migration_history():
    from apply_migrations import validate_untracked_schema

    validate_untracked_schema([], [])


def test_existing_database_with_recorded_migrations_can_continue():
    from apply_migrations import validate_untracked_schema

    validate_untracked_schema(
        [("public", "users"), ("public", "resumes")],
        [("000_core_schema.sql",)],
    )


def test_untracked_tables_in_custom_schema_are_rejected():
    from apply_migrations import validate_untracked_schema

    with pytest.raises(RuntimeError, match="tenant_a.users"):
        validate_untracked_schema([("tenant_a", "users")], [])


def test_existing_table_discovery_uses_postgres_catalogs():
    from apply_migrations import _existing_application_tables

    class Result:
        def fetchall(self):
            return [("public", "users"), ("public", "resumes")]

    class Connection:
        query = ""

        def execute(self, query):
            self.query = query
            return Result()

    connection = Connection()
    assert _existing_application_tables(connection) == [
        ("public", "users"),
        ("public", "resumes"),
    ]
    assert "pg_catalog.pg_class" in connection.query
    assert "information_schema.tables" not in connection.query


def test_migration_history_accepts_empty_and_valid_prefix():
    from apply_migrations import MIGRATION_FILES, validate_migration_history

    validate_migration_history([])
    validate_migration_history(list(MIGRATION_FILES[:3]))


def test_migration_history_rejects_missing_middle_migration():
    from apply_migrations import MIGRATION_FILES, validate_migration_history

    with pytest.raises(RuntimeError, match="incomplete or out of order"):
        validate_migration_history([MIGRATION_FILES[0], MIGRATION_FILES[2]])


def test_migration_history_rejects_unknown_migration():
    from apply_migrations import MIGRATION_FILES, validate_migration_history

    with pytest.raises(RuntimeError, match="unknown migrations"):
        validate_migration_history([MIGRATION_FILES[0], "99999999_manual.sql"])


def test_migration_history_rejects_out_of_order_records():
    from apply_migrations import MIGRATION_FILES, validate_migration_history

    with pytest.raises(RuntimeError, match="incomplete or out of order"):
        validate_migration_history([MIGRATION_FILES[1], MIGRATION_FILES[0]])


def test_migration_history_rejects_duplicate_records():
    from apply_migrations import MIGRATION_FILES, validate_migration_history

    with pytest.raises(RuntimeError, match="duplicate migration names"):
        validate_migration_history([MIGRATION_FILES[0], MIGRATION_FILES[0]])
