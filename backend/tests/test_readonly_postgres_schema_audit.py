"""Unit tests for the read-only PostgreSQL schema audit helpers."""

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from audit_postgres_schema_readonly import (  # noqa: E402
    compare_migration_checksums,
    get_audit_database_url,
)


def test_migration_comparison_reports_matching_missing_unknown_and_changed():
    local = {
        "001_core.sql": "a" * 64,
        "002_added.sql": "b" * 64,
        "003_changed.sql": "c" * 64,
    }
    ledger = [
        {"migration_name": "001_core.sql", "checksum": "a" * 64, "applied_at": None},
        {"migration_name": "003_changed.sql", "checksum": "d" * 64, "applied_at": None},
        {"migration_name": "legacy.sql", "checksum": "e" * 64, "applied_at": None},
    ]

    result = compare_migration_checksums(local, ledger)

    assert result == {
        "matching": ["001_core.sql"],
        "missing_from_database": ["002_added.sql"],
        "unknown_to_local_chain": ["legacy.sql"],
        "checksum_mismatch": ["003_changed.sql"],
    }


def test_migration_comparison_handles_empty_ledger():
    result = compare_migration_checksums({"001_core.sql": "a" * 64}, [])

    assert result == {
        "matching": [],
        "missing_from_database": ["001_core.sql"],
        "unknown_to_local_chain": [],
        "checksum_mismatch": [],
    }


def test_migration_comparison_handles_empty_local_chain():
    ledger = [{"migration_name": "legacy.sql", "checksum": "e" * 64}]

    result = compare_migration_checksums({}, ledger)

    assert result == {
        "matching": [],
        "missing_from_database": [],
        "unknown_to_local_chain": ["legacy.sql"],
        "checksum_mismatch": [],
    }



def test_audit_requires_dedicated_url_and_never_falls_back_to_database_url():
    with pytest.raises(RuntimeError, match="will not fall back"):
        get_audit_database_url({"DATABASE_URL": "postgresql://application-db"})


def test_audit_uses_only_explicit_audit_url():
    url = "postgresql://audit-role@restored-copy/careermatch"
    assert get_audit_database_url(
        {"POSTGRES_AUDIT_URL": url, "DATABASE_URL": "postgresql://application-db"}
    ) == url
