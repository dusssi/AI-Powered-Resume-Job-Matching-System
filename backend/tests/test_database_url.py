"""DATABASE_URL validation (ADR-001 D-07)."""
from __future__ import annotations

import pytest

from backend.app.database.connection import validate_database_url


def test_accepts_supported_postgresql_and_sqlite_urls():
    assert validate_database_url("postgresql://user:secret@db:5432/resume_match")
    assert validate_database_url("postgresql+psycopg://user:secret@db:5432/resume_match")
    assert validate_database_url("sqlite:////tmp/example.db")


def test_unencoded_reserved_character_in_password_is_explained():
    with pytest.raises(RuntimeError) as excinfo:
        validate_database_url("postgresql://user:p@ss:w/rd@db:5432/resume_match")
    message = str(excinfo.value)
    assert "percent-encoded" in message
    assert "p%40ss%3Aw%2Frd" in message


def test_unknown_driver_is_rejected_with_the_supported_list():
    with pytest.raises(RuntimeError) as excinfo:
        validate_database_url("mysql://user:secret@db:3306/resume_match")
    assert "Unsupported DATABASE_URL driver 'mysql'" in str(excinfo.value)
    assert "postgresql" in str(excinfo.value)


def test_postgresql_url_without_database_name_is_rejected():
    with pytest.raises(RuntimeError) as excinfo:
        validate_database_url("postgresql://user:secret@db:5432")
    assert "missing the database name" in str(excinfo.value)
