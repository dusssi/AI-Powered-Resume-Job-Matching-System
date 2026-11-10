"""Unit tests for the aggregate-only PostgreSQL integrity audit."""

import sys
from pathlib import Path

import pytest
from psycopg import sql

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from audit_postgres_data_integrity_readonly import (  # noqa: E402
    _orphan_count,
    get_data_audit_config,
    validate_audit_database,
)


def test_data_audit_requires_dedicated_url():
    with pytest.raises(RuntimeError, match="POSTGRES_DATA_AUDIT_URL"):
        get_data_audit_config({"DATABASE_URL": "postgresql://not-used"})


def test_data_audit_requires_expected_database():
    with pytest.raises(RuntimeError, match="EXPECTED_DATABASE"):
        get_data_audit_config({"POSTGRES_DATA_AUDIT_URL": "postgresql://audit"})


def test_data_audit_uses_only_explicit_values():
    assert get_data_audit_config(
        {
            "POSTGRES_DATA_AUDIT_URL": "postgresql://audit",
            "CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE": "careermatch_audit",
            "DATABASE_URL": "postgresql://production",
        }
    ) == ("postgresql://audit", "careermatch_audit")


def test_data_audit_rejects_wrong_database():
    with pytest.raises(RuntimeError, match="does not match"):
        validate_audit_database("production", "careermatch_audit")


def test_data_audit_accepts_exact_database():
    validate_audit_database("careermatch_audit", "careermatch_audit")


def test_orphan_count_uses_composed_query_and_returns_aggregate_only():
    class Result:
        def fetchone(self):
            return {"orphan_count": 3}

    class Connection:
        query = None

        def execute(self, query):
            self.query = query
            return Result()

    connection = Connection()
    foreign_key = {
        "child_schema": "public",
        "child_table": "child",
        "child_columns": ["tenant_id", "owner_id"],
        "parent_schema": "public",
        "parent_table": "parent",
        "parent_columns": ["tenant_id", "id"],
        "match_type": "s",
    }
    assert _orphan_count(connection, foreign_key) == 3
    assert isinstance(connection.query, sql.Composed)


def test_orphan_count_rejects_malformed_composite_key_metadata():
    class Connection:
        def execute(self, _query):
            raise AssertionError("Query must not execute for malformed metadata.")

    with pytest.raises(RuntimeError, match="Invalid foreign-key"):
        _orphan_count(
            Connection(),
            {
                "child_schema": "public",
                "child_table": "child",
                "child_columns": ["owner_id"],
                "parent_schema": "public",
                "parent_table": "parent",
                "parent_columns": [],
                "match_type": "s",
            },
        )
