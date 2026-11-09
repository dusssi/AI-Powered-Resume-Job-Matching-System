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
