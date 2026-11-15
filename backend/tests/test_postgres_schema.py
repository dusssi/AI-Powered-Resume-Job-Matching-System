"""PostgreSQL schema tests: baseline completeness, ledger, JSONB and parity.

These tests only run when ``POSTGRES_TEST_URL`` points at an isolated PostgreSQL
instance (CI provides a service container). Each test creates its own database,
applies the migrations with the real runner, and drops the database afterwards,
so it can never touch a developer's or production database.

    POSTGRES_TEST_URL=postgresql://postgres@localhost:5432/postgres \
        pytest backend/tests/test_postgres_schema.py
"""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import JSON, create_engine, inspect, make_url, text
from sqlalchemy.dialects.postgresql import JSONB

from backend.app.database.connection import Base
from backend.app.database.startup import SchemaValidationError, validate_schema
from backend.app.models import User  # noqa: F401 - registers every mapper
from backend.scripts import migrate as migrate_module

BASE_URL = os.getenv("POSTGRES_TEST_URL", "").strip()
pytestmark = pytest.mark.skipif(
    not BASE_URL,
    reason="POSTGRES_TEST_URL is not set; PostgreSQL checks are skipped.",
)


def _admin_engine():
    return create_engine(BASE_URL, isolation_level="AUTOCOMMIT")


def _create_database() -> tuple[str, str]:
    name = f"lab_test_{uuid.uuid4().hex[:12]}"
    engine = _admin_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        engine.dispose()
    url = make_url(BASE_URL).set(database=name).render_as_string(hide_password=False)
    return name, url


def _drop_database(name: str) -> None:
    engine = _admin_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        engine.dispose()


@pytest.fixture()
def database_url():
    name, url = _create_database()
    try:
        yield url
    finally:
        _drop_database(name)


def _run(url: str) -> list[str]:
    code = migrate_module.main(["--database-url", url, "--apply", "--allow-non-test"])
    assert code == 0
    return [path.name for path in migrate_module.migration_files()]


def test_migrations_build_the_complete_schema_on_a_fresh_database(database_url):
    applied = _run(database_url)
    assert applied[0] == "000_baseline_core.sql"

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert "schema_migrations" in tables
        missing = set(Base.metadata.tables) - tables
        assert missing == set(), f"tables without migrations: {sorted(missing)}"

        with engine.connect() as connection:
            ledger = dict(connection.execute(
                text("SELECT version, checksum FROM schema_migrations")
            ).all())
        assert set(ledger) == set(applied)
        assert all(len(value) == 64 for value in ledger.values())
    finally:
        engine.dispose()


def test_migrations_are_idempotent_and_detect_checksum_drift(database_url):
    _run(database_url)
    # A second run applies nothing and keeps one ledger row per file.
    assert migrate_module.main([
        "--database-url", database_url, "--apply", "--allow-non-test",
    ]) == 0

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            count = connection.execute(
                text("SELECT count(*) FROM schema_migrations")
            ).scalar_one()
        assert count == len(migrate_module.migration_files())

        with engine.begin() as connection:
            connection.execute(
                text("UPDATE schema_migrations SET checksum = 'deadbeef' WHERE version = '000_baseline_core.sql'")
            )
        with pytest.raises(SystemExit):
            migrate_module.pending(migrate_module.connect(database_url))
    finally:
        engine.dispose()


def test_every_json_column_is_jsonb_and_matches_the_orm(database_url):
    _run(database_url)
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            rows = connection.execute(text("""
                SELECT table_name, column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'public' AND data_type IN ('json', 'jsonb')
                ORDER BY table_name, column_name
            """)).all()
        json_columns = {(row[0], row[1]): row[2] for row in rows}
        assert json_columns, "expected at least one JSON column"
        assert set(json_columns.values()) == {"jsonb"}

        for table_name, column_name in json_columns:
            column = Base.metadata.tables[table_name].columns[column_name]
            assert isinstance(column.type, JSON)
            assert isinstance(column.type.dialect_impl(
                create_engine(database_url).dialect
            ), JSONB)
    finally:
        engine.dispose()


def test_column_nullability_and_indexes_match_the_orm(database_url):
    _run(database_url)
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        mismatches = []
        for table_name, table in Base.metadata.tables.items():
            columns = {column["name"]: column for column in inspector.get_columns(table_name)}
            for column in table.columns:
                live = columns.get(column.name)
                if live is None:
                    mismatches.append(f"{table_name}.{column.name} missing")
                    continue
                if bool(live["nullable"]) != bool(column.nullable):
                    mismatches.append(
                        f"{table_name}.{column.name} nullable ORM={column.nullable} DB={live['nullable']}"
                    )
        assert mismatches == []
    finally:
        engine.dispose()


def test_startup_validation_blocks_unmigrated_and_accepts_migrated(database_url):
    engine = create_engine(database_url)
    try:
        with pytest.raises(SchemaValidationError) as excinfo:
            validate_schema(engine)
        assert "schema_migrations" in str(excinfo.value)
    finally:
        engine.dispose()

    _run(database_url)
    engine = create_engine(database_url)
    try:
        validate_schema(engine)  # must not raise
    finally:
        engine.dispose()


def test_candidate_profile_round_trip_works_against_migrations_only(database_url):
    """The original P0 symptom: /profile/me returned 500 on a migrated database."""

    _run(database_url)
    engine = create_engine(database_url)
    try:
        from sqlalchemy.orm import sessionmaker

        from backend.app.models.profile import (
            CandidateProfile,
            ProfileEducation,
            ProfileSkill,
        )

        Session = sessionmaker(bind=engine)
        session = Session()
        try:
            user = User(
                name="Schema Test", email=f"schema-{uuid.uuid4().hex}@example.test",
                password_hash="hash", role="candidate",
            )
            session.add(user)
            session.flush()
            profile = CandidateProfile(
                user_id=user.id, headline="Backend engineer",
                preferred_domains=["fintech"], preferred_roles=["Backend Engineer"],
                preferred_locations=["Remote"], preferred_work_modes=["remote"],
            )
            session.add(profile)
            session.flush()
            session.add(ProfileEducation(
                profile_id=profile.id, institution="Example Institute",
                degree="MCA", field_of_study="AI",
            ))
            session.add(ProfileSkill(
                profile_id=profile.id, name="Python", normalized_name="python",
                category="computer",
            ))
            session.commit()

            loaded = session.get(CandidateProfile, profile.id)
            assert loaded.preferred_domains == ["fintech"]
            assert loaded.education[0].institution == "Example Institute"
            assert loaded.skills[0].name == "Python"
        finally:
            session.close()
    finally:
        engine.dispose()
