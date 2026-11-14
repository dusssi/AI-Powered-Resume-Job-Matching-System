"""Aggregate-only, read-only PostgreSQL data-integrity audit.

This utility reads row counts and referential-integrity aggregates. It never
returns application row values and never executes DDL or DML.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


def get_data_audit_config(environ: dict[str, str] | None = None) -> tuple[str, str]:
    """Require a dedicated URL and an exact expected database name."""
    source = os.environ if environ is None else environ
    url = source.get("POSTGRES_DATA_AUDIT_URL")
    expected = source.get("CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE")
    if not url:
        raise RuntimeError(
            "POSTGRES_DATA_AUDIT_URL is required; DATABASE_URL is never used as fallback."
        )
    if not expected or not expected.strip():
        raise RuntimeError(
            "CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE must name the exact audit database."
        )
    return url, expected


def validate_audit_database(actual: str | None, expected: str) -> None:
    """Fail closed when the connected database is not the named audit copy."""
    if not actual or actual != expected:
        raise RuntimeError(
            "Connected database does not match "
            "CAREERMATCH_DATA_AUDIT_EXPECTED_DATABASE."
        )


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _table_rows(connection: psycopg.Connection) -> list[dict[str, Any]]:
    return connection.execute(
        """
        SELECT ns.nspname AS table_schema, cls.relname AS table_name
        FROM pg_catalog.pg_class AS cls
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = cls.relnamespace
        WHERE cls.relkind IN ('r', 'p')
          AND ns.nspname NOT IN ('information_schema')
          AND ns.nspname NOT LIKE 'pg_%'
        ORDER BY ns.nspname, cls.relname
        """
    ).fetchall()


def _foreign_key_rows(connection: psycopg.Connection) -> list[dict[str, Any]]:
    return connection.execute(
        """
        SELECT con.oid AS constraint_oid,
               con.conname AS constraint_name,
               child_ns.nspname AS child_schema,
               child.relname AS child_table,
               parent_ns.nspname AS parent_schema,
               parent.relname AS parent_table,
               array_agg(child_att.attname ORDER BY child_key.ordinality) AS child_columns,
               array_agg(parent_att.attname ORDER BY child_key.ordinality) AS parent_columns,
               con.confmatchtype AS match_type,
               con.convalidated AS validated
        FROM pg_catalog.pg_constraint AS con
        JOIN pg_catalog.pg_class AS child ON child.oid = con.conrelid
        JOIN pg_catalog.pg_namespace AS child_ns ON child_ns.oid = child.relnamespace
        JOIN pg_catalog.pg_class AS parent ON parent.oid = con.confrelid
        JOIN pg_catalog.pg_namespace AS parent_ns ON parent_ns.oid = parent.relnamespace
        CROSS JOIN LATERAL unnest(con.conkey) WITH ORDINALITY
            AS child_key(attnum, ordinality)
        JOIN pg_catalog.pg_attribute AS child_att
          ON child_att.attrelid = child.oid
         AND child_att.attnum = child_key.attnum
        JOIN LATERAL unnest(con.confkey) WITH ORDINALITY
            AS parent_key(attnum, ordinality)
          ON parent_key.ordinality = child_key.ordinality
        JOIN pg_catalog.pg_attribute AS parent_att
          ON parent_att.attrelid = parent.oid
         AND parent_att.attnum = parent_key.attnum
        WHERE con.contype = 'f'
          AND child_ns.nspname NOT IN ('information_schema')
          AND child_ns.nspname NOT LIKE 'pg_%'
        GROUP BY con.oid, con.conname, child_ns.nspname, child.relname,
                 parent_ns.nspname, parent.relname, con.confmatchtype,
                 con.convalidated
        ORDER BY child_ns.nspname, child.relname, con.conname
        """
    ).fetchall()


def _orphan_count(
    connection: psycopg.Connection, foreign_key: dict[str, Any]
) -> int:
    child_cols = list(foreign_key["child_columns"])
    parent_cols = list(foreign_key["parent_columns"])
    if not child_cols or len(child_cols) != len(parent_cols):
        raise RuntimeError("Invalid foreign-key catalog metadata.")

    child_alias = sql.Identifier("child")
    parent_alias = sql.Identifier("parent")
    match_terms = [
        sql.SQL("{}.{} = {}.{}").format(
            child_alias,
            sql.Identifier(child_col),
            parent_alias,
            sql.Identifier(parent_col),
        )
        for child_col, parent_col in zip(child_cols, parent_cols, strict=True)
    ]
    match_predicate = sql.SQL(" AND ").join(match_terms)
    all_non_null = sql.SQL(" AND ").join(
        sql.SQL("{}.{} IS NOT NULL").format(child_alias, sql.Identifier(col))
        for col in child_cols
    )

    # MATCH SIMPLE (the PostgreSQL default): any NULL exempts the row from
    # the FK match. MATCH FULL: a partially NULL key is itself invalid.
    if foreign_key["match_type"] == "f":
        any_null = sql.SQL(" OR ").join(
            sql.SQL("{}.{} IS NULL").format(child_alias, sql.Identifier(col))
            for col in child_cols
        )
        any_non_null = sql.SQL(" OR ").join(
            sql.SQL("{}.{} IS NOT NULL").format(child_alias, sql.Identifier(col))
            for col in child_cols
        )
        partial_null = sql.SQL("(({}) AND ({}))").format(any_null, any_non_null)
        missing_parent = sql.SQL(
            "(({}) AND NOT EXISTS (SELECT 1 FROM {} AS {} WHERE {}))"
        ).format(
            all_non_null,
            sql.Identifier(foreign_key["parent_schema"], foreign_key["parent_table"]),
            parent_alias,
            match_predicate,
        )
        invalid_predicate = sql.SQL("{} OR {}").format(partial_null, missing_parent)
    else:
        invalid_predicate = sql.SQL(
            "(({}) AND NOT EXISTS (SELECT 1 FROM {} AS {} WHERE {}))"
        ).format(
            all_non_null,
            sql.Identifier(foreign_key["parent_schema"], foreign_key["parent_table"]),
            parent_alias,
            match_predicate,
        )

    query = sql.SQL("SELECT count(*) AS orphan_count FROM {} AS {} WHERE {}").format(
        sql.Identifier(foreign_key["child_schema"], foreign_key["child_table"]),
        child_alias,
        invalid_predicate,
    )
    return int(connection.execute(query).fetchone()["orphan_count"])


def collect_integrity_report(connection: psycopg.Connection, expected_database: str) -> dict[str, Any]:
    """Collect aggregate counts and FK integrity results in a read-only transaction."""
    with connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        read_only = connection.execute(
            "SHOW transaction_read_only"
        ).fetchone()["transaction_read_only"]
        if str(read_only).lower() not in {"on", "true", "1"}:
            raise RuntimeError("PostgreSQL did not confirm a read-only transaction.")

        identity = connection.execute(
            """
            SELECT current_database() AS database,
                   current_user AS database_user,
                   current_setting('server_version') AS server_version
            """
        ).fetchone()
        validate_audit_database(identity["database"], expected_database)

        tables = _table_rows(connection)
        row_counts = []
        for table in tables:
            query = sql.SQL("SELECT count(*) AS row_count FROM {}").format(
                sql.Identifier(table["table_schema"], table["table_name"])
            )
            row_counts.append(
                {
                    "table_schema": table["table_schema"],
                    "table_name": table["table_name"],
                    "row_count": int(connection.execute(query).fetchone()["row_count"]),
                }
            )

        foreign_keys = _foreign_key_rows(connection)
        foreign_key_results = []
        for foreign_key in foreign_keys:
            foreign_key_results.append(
                {
                    "constraint_name": foreign_key["constraint_name"],
                    "child_table": (
                        f'{foreign_key["child_schema"]}.{foreign_key["child_table"]}'
                    ),
                    "parent_table": (
                        f'{foreign_key["parent_schema"]}.{foreign_key["parent_table"]}'
                    ),
                    "validated": bool(foreign_key["validated"]),
                    "orphan_count": _orphan_count(connection, foreign_key),
                }
            )

        unvalidated_constraints = connection.execute(
            """
            SELECT ns.nspname AS table_schema, tbl.relname AS table_name,
                   con.conname AS constraint_name
            FROM pg_catalog.pg_constraint AS con
            JOIN pg_catalog.pg_class AS tbl ON tbl.oid = con.conrelid
            JOIN pg_catalog.pg_namespace AS ns ON ns.oid = tbl.relnamespace
            WHERE NOT con.convalidated
              AND ns.nspname NOT IN ('information_schema')
              AND ns.nspname NOT LIKE 'pg_%'
            ORDER BY ns.nspname, tbl.relname, con.conname
            """
        ).fetchall()

        invalid_indexes = connection.execute(
            """
            SELECT ns.nspname AS table_schema, tbl.relname AS table_name,
                   idx.relname AS index_name,
                   ind.indisvalid AS is_valid,
                   ind.indisready AS is_ready
            FROM pg_catalog.pg_index AS ind
            JOIN pg_catalog.pg_class AS idx ON idx.oid = ind.indexrelid
            JOIN pg_catalog.pg_class AS tbl ON tbl.oid = ind.indrelid
            JOIN pg_catalog.pg_namespace AS ns ON ns.oid = tbl.relnamespace
            WHERE (NOT ind.indisvalid OR NOT ind.indisready)
              AND ns.nspname NOT IN ('information_schema')
              AND ns.nspname NOT LIKE 'pg_%'
            ORDER BY ns.nspname, tbl.relname, idx.relname
            """
        ).fetchall()

        return {
            "audit_mode": "read_only_aggregate_data_integrity",
            "database": dict(identity),
            "transaction_read_only": str(read_only),
            "table_row_counts": row_counts,
            "foreign_key_checks": foreign_key_results,
            "unvalidated_constraints": unvalidated_constraints,
            "invalid_indexes": invalid_indexes,
            "summary": {
                "table_count": len(row_counts),
                "foreign_key_count": len(foreign_key_results),
                "orphan_foreign_key_count": sum(
                    item["orphan_count"] for item in foreign_key_results
                ),
                "unvalidated_constraint_count": len(unvalidated_constraints),
                "invalid_index_count": len(invalid_indexes),
            },
            "limitations": [
                "Only aggregate row counts and referential-integrity counts are returned.",
                "No application row values or resume contents are returned.",
                "No DDL/DML or schema changes are performed.",
                "Run only against a separately restored audit copy; row counts may be expensive on large tables.",
            ],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        database_url, expected_database = get_data_audit_config()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc

    with psycopg.connect(
        database_url,
        autocommit=False,
        options="-c default_transaction_read_only=on",
        row_factory=dict_row,
    ) as connection:
        report = collect_integrity_report(connection, expected_database)

    rendered = json.dumps(report, indent=2, default=_json_default) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Read-only data-integrity audit written to {args.output}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
