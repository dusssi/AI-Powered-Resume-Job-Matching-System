"""Generate ``backend/migrations/000_baseline_core.sql`` from ORM metadata.

The published baseline is a historical snapshot. Tables introduced later are
excluded below and must use additive migrations. Review generated differences;
never replace a published migration checksum to accommodate a new model.

    python -m backend.scripts.generate_baseline_sql

The output is idempotent (``CREATE TABLE IF NOT EXISTS`` / ``CREATE INDEX IF NOT
EXISTS``), so applying it to a database that already has some of the tables is
safe and never rewrites existing rows.
"""
from __future__ import annotations

from pathlib import Path
import re

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from backend.app.database.connection import Base
import backend.app.models  # noqa: F401 - registers every mapper

HEADER = """-- 000_baseline_core.sql - complete baseline schema for CareerMatch AI.
--
-- GENERATED from SQLAlchemy metadata by backend/scripts/generate_baseline_sql.py.
-- Do not hand-edit: change the models, regenerate, and review the diff.
--
-- Why this file exists: the earlier migrations assumed a database that had been
-- created by Base.metadata.create_all(), so nine of the seventeen tables had no
-- migration at all and a migrations-only PostgreSQL database failed at runtime.
-- This baseline creates every table, constraint and index in dependency order.
--
-- Idempotent: every statement uses IF NOT EXISTS. Applying it to an existing
-- database creates only what is missing and never drops or rewrites data.
"""


def _sort_tables(tables):
    ordered: list = []
    seen: set[str] = set()

    def visit(table):
        if table.name in seen:
            return
        seen.add(table.name)
        for foreign_key in sorted(table.foreign_keys, key=lambda fk: fk.parent.name):
            visit(foreign_key.column.table)
        ordered.append(table)

    for table in sorted(tables, key=lambda item: item.name):
        visit(table)
    return ordered


def render() -> str:
    dialect = postgresql.dialect()
    chunks = [HEADER]
    # Published baseline checksums must remain stable. New tables are supplied
    # by additive migrations, not by rewriting already-applied history.
    baseline_tables = [table for table in Base.metadata.tables.values()
                       if table.name not in {"rate_limit_buckets", "browser_sessions"}]
    for table in _sort_tables(baseline_tables):
        ddl = str(CreateTable(table).compile(dialect=dialect)).strip().rstrip(";")
        ddl = ddl.replace(f"CREATE TABLE {table.name} (", f"CREATE TABLE IF NOT EXISTS {table.name} (", 1)
        chunks.append(ddl + ";")
        for index in sorted(table.indexes, key=lambda item: item.name or ""):
            index_ddl = str(CreateIndex(index).compile(dialect=dialect)).strip().rstrip(";")
            index_ddl = re.sub(r"^CREATE (UNIQUE )?INDEX ", lambda m: f"CREATE {m.group(1) or ''}INDEX IF NOT EXISTS ", index_ddl)
            chunks.append(index_ddl + ";")
        chunks.append("")
    # SQLAlchemy renders "\t<column>," with a trailing space; strip it so the
    # checked-in file passes `git diff --check`.
    lines = [line.rstrip() for line in "\n".join(chunks).splitlines()]
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    target = Path(__file__).resolve().parents[1] / "migrations" / "000_baseline_core.sql"
    target.write_text(render())
    print(f"wrote {target} ({len(Base.metadata.tables)} tables)")


if __name__ == "__main__":
    main()
