from __future__ import annotations

from backend.app.database.reconciliation import SchemaIssue
from backend.scripts import migrate


class ReadOnlyCursor:
    def __init__(self):
        self.result = None
        self.row = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, query, _params=None):
        statement = query.lstrip().split(None, 1)[0].upper()
        if statement not in {"SELECT", "WITH"}:
            raise AssertionError(f"read-only operation attempted: {statement}")
        if "information_schema.tables" in query:
            self.row = (False,)
        elif "SELECT version, checksum FROM schema_migrations" in query:
            self.result = []

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.result or []


class ReadOnlyConnection:
    def __init__(self):
        self.statements = []
        self.closed = False

    def cursor(self):
        cursor = ReadOnlyCursor()
        original_execute = cursor.execute

        def execute(query, params=None):
            self.statements.append(query)
            return original_execute(query, params)

        cursor.execute = execute
        return cursor

    def close(self):
        self.closed = True


def test_missing_ledger_pending_query_is_read_only(tmp_path, monkeypatch):
    migrations = []
    for name in ("000_baseline_core.sql", "001_incremental.sql"):
        path = tmp_path / name
        path.write_text("-- test migration\n", encoding="utf-8")
        migrations.append(path)

    connection = ReadOnlyConnection()
    monkeypatch.setattr(migrate, "connect", lambda _url: connection)
    monkeypatch.setattr(migrate, "migration_files", lambda: migrations)

    assert migrate.pending(connection) == migrations
    assert connection.statements
    assert all(
        statement.lstrip().split(None, 1)[0].upper() == "SELECT"
        for statement in connection.statements
    )


def test_reconciliation_allows_only_the_reviewed_application_workflow_additions():
    workflow_fk = repr([
        (("job_posting_id",), "job_postings", ("id",), "RESTRICT"),
        (("resume_id",), "resumes", ("id",), "SET NULL"),
        (("resume_version_id",), "resume_versions", ("id",), "RESTRICT"),
        (("user_id",), "users", ("id",), "CASCADE"),
    ])
    before_workflow_fk = repr([
        (("job_posting_id",), "job_postings", ("id",), "RESTRICT"),
        (("resume_id",), "resumes", ("id",), "SET NULL"),
        (("user_id",), "users", ("id",), "CASCADE"),
    ])
    accepted = migrate.SchemaReport(issues=[
        SchemaIssue("missing_column", "job_postings.details", "present", "missing"),
        SchemaIssue(
            "missing_column", "applications.resume_version_id", "present", "missing"
        ),
        SchemaIssue(
            "foreign_key_mismatch",
            "applications",
            workflow_fk,
            before_workflow_fk,
        ),
    ])
    assert migrate._unsupported_reconciliation_issues(accepted) == []

    unrelated = migrate.SchemaReport(issues=[
        SchemaIssue("missing_column", "users.is_admin", "present", "missing"),
        SchemaIssue(
            "foreign_key_mismatch",
            "applications",
            workflow_fk,
            repr([
                (("job_posting_id",), "job_postings", ("id",), "RESTRICT"),
            ]),
        ),
    ])
    assert set(migrate._unsupported_reconciliation_issues(unrelated)) == {
        "missing_column:users.is_admin",
        "foreign_key_mismatch:applications",
    }


def test_candidate_application_workflow_migration_is_additive_and_reviewed():
    migration = migrate._migration_file(
        "20261125_candidate_application_workflow.sql"
    ).read_text(encoding="utf-8").lower()
    assert "add column if not exists details jsonb" in migration
    assert "add column if not exists resume_version_id integer" in migration
    assert "references public.resume_versions(id)" in migration
    assert "on delete restrict" in migration
    assert "create index if not exists ix_applications_resume_version_id" in migration
    assert "drop table" not in migration
    assert "truncate " not in migration
    assert "delete from public.applications" not in migration
