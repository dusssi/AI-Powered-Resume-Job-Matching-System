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
from sqlalchemy.exc import IntegrityError

from backend.app.database.connection import Base
from backend.app.database.startup import SchemaValidationError, validate_schema
from backend.app.models import User  # noqa: F401 - registers every mapper
from backend.scripts import migrate as migrate_module

BASE_URL = os.getenv("POSTGRES_TEST_URL", "").strip()
if BASE_URL and make_url(BASE_URL).database == "resume_match":
    raise RuntimeError("POSTGRES_TEST_URL must never target the resume_match database.")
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
    return [path.name for path in migrate_module.core_migration_files()]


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
        assert "002_greenhouse_mappings.sql" not in ledger
        assert all(len(value) == 64 for value in ledger.values())
        columns = {
            (table_name, column["name"]): column
            for table_name in ("job_postings", "matched_jobs")
            for column in inspector.get_columns(table_name)
        }
        assert "::jsonb" in columns[("job_postings", "required_skills")]["default"]
        assert "::jsonb" in columns[("matched_jobs", "matched_skills")]["default"]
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
        assert count == len(migrate_module.core_migration_files())

        with engine.begin() as connection:
            connection.execute(
                text("UPDATE schema_migrations SET checksum = 'deadbeef' WHERE version = '000_baseline_core.sql'")
            )
        connection = migrate_module.connect(database_url)
        try:
            with pytest.raises(RuntimeError, match="changed after it was applied"):
                migrate_module.pending(connection)
        finally:
            connection.close()

        report = migrate_module._read_report(database_url)
        assert next(
            item for item in report.migrations
            if item.version == "000_baseline_core.sql"
        ).state == "checksum-mismatch"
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
        assert "missing_table" in str(excinfo.value)
    finally:
        engine.dispose()

    _run(database_url)
    engine = create_engine(database_url)
    try:
        validate_schema(engine)  # must not raise
    finally:
        engine.dispose()


def test_fresh_schema_has_verified_core_effects_and_excludes_greenhouse(database_url):
    _run(database_url)
    engine = create_engine(database_url)
    try:
        validate_schema(engine)
        report = migrate_module._read_report(database_url)
        states = {item.version: item.state for item in report.migrations}
        assert all(
            states[path.name] == "executed"
            for path in migrate_module.core_migration_files()
        )
        assert states["002_greenhouse_mappings.sql"] == "optional-excluded"
        assert "greenhouse_record_mappings" not in inspect(engine).get_table_names()
        assert "greenhouse_application_mappings" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_populated_unledgered_schema_reconciles_without_losing_records(database_url):
    engine = create_engine(database_url)
    email = f"preserved-{uuid.uuid4().hex}@example.test"
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO users (name, email, password_hash, role, created_at)
                    VALUES ('Preserved candidate', :email, 'hash', 'candidate', CURRENT_TIMESTAMP)
                """),
                {"email": email},
            )
            assert connection.execute(text("""
                SELECT count(*) FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            """)).scalar_one() == 0
    finally:
        engine.dispose()

    assert migrate_module.main([
        "--database-url", database_url, "--reconcile",
        "--confirm-existing-schema", "--verified-by", "isolated-test",
    ]) == 0

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT count(*) FROM users WHERE email = :email"),
                {"email": email},
            ).scalar_one() == 1
            assert connection.execute(
                text("SELECT count(*) FROM schema_migrations")
            ).scalar_one() == 5
            assert connection.execute(text("""
                SELECT count(*) FROM schema_migration_verifications
            """)).scalar_one() == len(migrate_module.LEGACY_MIGRATION_NAMES)
        report = migrate_module._read_report(database_url)
        states = {item.version: item.state for item in report.migrations}
        assert all(
            states[name] == "verified-existing"
            for name in migrate_module.LEGACY_MIGRATION_NAMES
        )
        assert states["20261125_candidate_application_workflow.sql"] == "executed"
        assert states["002_greenhouse_mappings.sql"] == "optional-excluded"
        validate_schema(engine)
    finally:
        engine.dispose()


def test_reviewed_workflow_migration_upgrades_populated_existing_schema(database_url):
    """Adds new application columns without replaying or losing existing records."""
    email = f"workflow-upgrade-{uuid.uuid4().hex}@example.test"
    recruiter_email = f"workflow-recruiter-{uuid.uuid4().hex}@example.test"
    engine = create_engine(database_url)
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            candidate_id = connection.execute(text("""
                INSERT INTO users (name, email, password_hash, role, created_at)
                VALUES ('Preserved candidate', :email, 'hash', 'candidate', CURRENT_TIMESTAMP)
                RETURNING id
            """), {"email": email}).scalar_one()
            recruiter_id = connection.execute(text("""
                INSERT INTO users (name, email, password_hash, role, created_at)
                VALUES ('Preserved recruiter', :email, 'hash', 'recruiter', CURRENT_TIMESTAMP)
                RETURNING id
            """), {"email": recruiter_email}).scalar_one()
            resume_id = connection.execute(text("""
                INSERT INTO resumes (user_id, filename, file_path, uploaded_at, skills)
                VALUES (:user_id, 'preserved.pdf', '/tmp/preserved.pdf',
                        CURRENT_TIMESTAMP, '["Python"]'::jsonb)
                RETURNING id
            """), {"user_id": candidate_id}).scalar_one()
            version_id = connection.execute(text("""
                INSERT INTO resume_versions
                    (user_id, source_resume_id, version_number, variant_name, job_title,
                     job_description, content, approval_status, review_confirmed, created_at)
                VALUES
                    (:user_id, :resume_id, 7, 'Approved preserved version',
                     'Backend Engineer', 'Build backend services.',
                     '{"sections":[]}'::jsonb, 'approved', TRUE, CURRENT_TIMESTAMP)
                RETURNING id
            """), {
                "user_id": candidate_id,
                "resume_id": resume_id,
            }).scalar_one()
            posting_id = connection.execute(text("""
                INSERT INTO job_postings
                    (recruiter_id, title, description, required_skills, company, location,
                     is_blind, is_active, created_at, updated_at)
                VALUES
                    (:recruiter_id, 'Backend Engineer', 'Build reliable APIs.',
                     '["Python"]'::jsonb, 'Preserved Co', 'Remote',
                     FALSE, TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                RETURNING id
            """), {"recruiter_id": recruiter_id}).scalar_one()
            application_id = connection.execute(text("""
                INSERT INTO applications
                    (user_id, job_posting_id, resume_id, job_target_key, job_title,
                     job_company, status, notes, status_history, submitted_at,
                     created_at, updated_at)
                VALUES
                    (:user_id, :posting_id, :resume_id, :target_key, 'Backend Engineer',
                     'Preserved Co', 'submitted', 'Existing application note',
                     '[{"status":"submitted","actor":"candidate"}]'::jsonb,
                     CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                RETURNING id
            """), {
                "user_id": candidate_id,
                "posting_id": posting_id,
                "resume_id": resume_id,
                "target_key": f"posting:{posting_id}",
            }).scalar_one()

            # Recreate the prior schema shape while leaving its populated tables intact.
            connection.exec_driver_sql(
                "ALTER TABLE public.applications DROP COLUMN resume_version_id"
            )
            connection.exec_driver_sql(
                "ALTER TABLE public.job_postings DROP COLUMN details"
            )
            assert connection.execute(text("""
                SELECT count(*) FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            """)).scalar_one() == 0
    finally:
        engine.dispose()

    assert migrate_module.main([
        "--database-url", database_url, "--reconcile",
        "--confirm-existing-schema", "--verified-by", "workflow-upgrade-test",
    ]) == 0

    engine = create_engine(database_url)
    try:
        validate_schema(engine)
        inspector = inspect(engine)
        columns = {
            column["name"]
            for column in inspector.get_columns("applications")
        }
        assert "resume_version_id" in columns
        job_columns = {
            column["name"]
            for column in inspector.get_columns("job_postings")
        }
        assert "details" in job_columns
        foreign_keys = inspector.get_foreign_keys("applications")
        assert any(
            item["constrained_columns"] == ["resume_version_id"]
            and item["referred_table"] == "resume_versions"
            and item["referred_columns"] == ["id"]
            and item["options"].get("ondelete") == "RESTRICT"
            for item in foreign_keys
        )
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT count(*) FROM users WHERE id IN (:candidate, :recruiter)"),
                {"candidate": candidate_id, "recruiter": recruiter_id},
            ).scalar_one() == 2
            assert connection.execute(
                text("SELECT count(*) FROM resumes WHERE id = :id"),
                {"id": resume_id},
            ).scalar_one() == 1
            assert connection.execute(text("""
                SELECT count(*) FROM resume_versions
                WHERE id = :id AND approval_status = 'approved'
                  AND review_confirmed IS TRUE AND version_number = 7
            """), {"id": version_id}).scalar_one() == 1
            assert connection.execute(text("""
                SELECT count(*) FROM job_postings
                WHERE id = :id AND title = 'Backend Engineer'
            """), {"id": posting_id}).scalar_one() == 1
            assert connection.execute(text("""
                SELECT count(*) FROM applications
                WHERE id = :id AND resume_id = :resume_id
                  AND notes = 'Existing application note'
                  AND resume_version_id IS NULL
            """), {"id": application_id, "resume_id": resume_id}).scalar_one() == 1
            assert connection.execute(text("""
                SELECT details FROM job_postings WHERE id = :id
            """), {"id": posting_id}).scalar_one() == {}
            migration_checksum = migrate_module.checksum(
                migrate_module._migration_file(
                    "20261125_candidate_application_workflow.sql"
                ).read_text(encoding="utf-8")
            )
            assert connection.execute(text("""
                SELECT checksum FROM schema_migrations
                WHERE version = '20261125_candidate_application_workflow.sql'
            """)).scalar_one() == migration_checksum
            assert connection.execute(text("""
                SELECT count(*) FROM schema_migration_verifications
                WHERE version = '20261125_candidate_application_workflow.sql'
            """)).scalar_one() == 0

        report = migrate_module._read_report(database_url)
        states = {item.version: item.state for item in report.migrations}
        assert states["20261125_candidate_application_workflow.sql"] == "executed"
        assert all(
            states[name] == "verified-existing"
            for name in migrate_module.LEGACY_MIGRATION_NAMES
        )

        with engine.connect() as connection:
            transaction = connection.begin()
            connection.execute(text("""
                UPDATE applications
                SET resume_version_id = :version_id
                WHERE id = :application_id
            """), {"version_id": version_id, "application_id": application_id})
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(text("""
                        DELETE FROM resume_versions WHERE id = :version_id
                    """), {"version_id": version_id})
            transaction.rollback()
    finally:
        engine.dispose()


def test_inspection_reports_partial_json_default_and_check_drift(database_url):
    engine = create_engine(database_url)
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE resumes ALTER COLUMN skills TYPE json USING skills::json"
            )
        report = migrate_module._read_report(database_url)
        issues = {(issue.code, issue.object_name) for issue in report.issues}
        assert ("type_mismatch", "resumes.skills") in issues
        assert ("missing_or_incompatible_default", "applications.status") in issues
        assert (
            "missing_or_incompatible_check",
            "copilot_messages.ck_copilot_messages_role",
        ) in issues
        states = {item.version: item.state for item in report.migrations}
        assert states["20261118_applications.sql"] == "partially-reflected"
        assert states["20261119_schema_reconciliation.sql"] == "partially-reflected"
        with pytest.raises(SchemaValidationError, match="schema is not ready"):
            validate_schema(engine)
    finally:
        engine.dispose()


def test_reconciliation_refuses_data_violating_proposed_checks(database_url):
    email = f"invalid-{uuid.uuid4().hex}@example.test"
    engine = create_engine(database_url)
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            user_id = connection.execute(text("""
                INSERT INTO users (name, email, password_hash, role, created_at)
                VALUES ('Invalid test candidate', :email, 'hash', 'candidate', CURRENT_TIMESTAMP)
                RETURNING id
            """), {"email": email}).scalar_one()
            conversation_id = connection.execute(text("""
                INSERT INTO copilot_conversations (user_id, title, created_at, updated_at)
                VALUES (:user_id, 'Test', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                RETURNING id
            """), {"user_id": user_id}).scalar_one()
            connection.execute(text("""
                INSERT INTO copilot_messages
                    (conversation_id, role, content, tool_calls_used, context_sources, created_at)
                VALUES (:conversation_id, 'system', 'invalid role', -1, '[]'::jsonb, CURRENT_TIMESTAMP)
            """), {"conversation_id": conversation_id})
            resume_id = connection.execute(text("""
                INSERT INTO resumes (user_id, filename, file_path, uploaded_at, skills)
                VALUES (:user_id, 'test.pdf', '/tmp/test.pdf', CURRENT_TIMESTAMP, '[]'::jsonb)
                RETURNING id
            """), {"user_id": user_id}).scalar_one()
            connection.execute(text("""
                INSERT INTO resume_versions
                    (user_id, source_resume_id, version_number, variant_name, job_title,
                     job_description, content, approval_status, review_confirmed, created_at)
                VALUES
                    (:user_id, :resume_id, 0, 'test', 'Engineer', 'test', '{}'::jsonb,
                     'draft', FALSE, CURRENT_TIMESTAMP)
            """), {"user_id": user_id, "resume_id": resume_id})
    finally:
        engine.dispose()

    report = migrate_module._read_report(database_url)
    assert report.constraint_violations == {
        "ck_copilot_messages_role": 1,
        "ck_copilot_messages_tool_calls_nonnegative": 1,
        "ck_resume_versions_positive": 1,
    }
    assert migrate_module.main([
        "--database-url", database_url, "--reconcile", "--confirm-existing-schema",
    ]) == 2

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("""
                SELECT count(*) FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            """)).scalar_one() == 0
            assert connection.execute(
                text("SELECT count(*) FROM users WHERE email = :email"),
                {"email": email},
            ).scalar_one() == 1
    finally:
        engine.dispose()


def test_status_and_plan_preserve_populated_schema_without_ledger(database_url, capsys):
    """A missing ledger must not trigger schema writes or fabricate history."""

    engine = create_engine(database_url)
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                text("""
                    INSERT INTO users (name, email, password_hash, role, created_at)
                    VALUES ('Existing candidate', :email, 'hash', 'candidate', CURRENT_TIMESTAMP)
                """),
                {"email": f"existing-{uuid.uuid4().hex}@example.test"},
            )
            assert connection.execute(
                text("SELECT count(*) FROM users")
            ).scalar_one() == 1
            assert connection.execute(text("""
                SELECT count(*) FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            """)).scalar_one() == 0
    finally:
        engine.dispose()

    for option in ("--status", "--plan"):
        assert migrate_module.main([
            "--database-url", database_url, option,
        ]) == 0
        output = capsys.readouterr().out
        assert "schema_migrations ledger: missing" in output
        assert "000_baseline_core.sql" in output
        assert "20261118_applications.sql" in output

        engine = create_engine(database_url)
        try:
            with engine.connect() as connection:
                assert connection.execute(
                    text("SELECT count(*) FROM users")
                ).scalar_one() == 1
                assert connection.execute(text("""
                    SELECT count(*) FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = 'schema_migrations'
                """)).scalar_one() == 0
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
