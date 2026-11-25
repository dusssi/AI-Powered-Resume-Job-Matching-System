from __future__ import annotations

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
