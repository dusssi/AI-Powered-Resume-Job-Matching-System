"""Read-only PostgreSQL schema comparison between a migrated reference and a target copy.

Only PostgreSQL catalog metadata is read. No application rows, DDL or DML are used.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row


def get_compare_config(environ: dict[str, str] | None = None) -> dict[str, str]:
    source = os.environ if environ is None else environ
    keys = (
        "POSTGRES_SCHEMA_COMPARE_SOURCE_URL",
        "POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE",
        "POSTGRES_SCHEMA_COMPARE_TARGET_URL",
        "POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE",
    )
    missing = [key for key in keys if not source.get(key, "").strip()]
    if missing:
        raise RuntimeError("Missing required schema comparison configuration: " + ", ".join(missing))
    return {key: source[key].strip() for key in keys}


def validate_database(actual: str | None, expected: str, label: str) -> None:
    if not actual or actual != expected:
        raise RuntimeError(f"{label} connection is not the explicitly expected audit database.")


def _catalog_snapshot(connection: psycopg.Connection) -> dict[str, list[dict[str, Any]]]:
    tables = connection.execute(
        """
        SELECT ns.nspname AS table_schema, cls.relname AS table_name,
               cls.relkind AS relation_kind
        FROM pg_catalog.pg_class AS cls
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = cls.relnamespace
        WHERE cls.relkind IN ('r', 'p')
          AND ns.nspname <> 'information_schema'
          AND ns.nspname NOT LIKE 'pg_%'
        ORDER BY ns.nspname, cls.relname
        """
    ).fetchall()
    columns = connection.execute(
        """
        SELECT ns.nspname AS table_schema, tbl.relname AS table_name,
               att.attname AS column_name,
               pg_catalog.format_type(att.atttypid, att.atttypmod) AS data_type,
               att.attnotnull AS not_null,
               pg_catalog.pg_get_expr(def.adbin, def.adrelid) AS column_default,
               att.attidentity AS identity_kind,
               att.attgenerated AS generated_kind
        FROM pg_catalog.pg_attribute AS att
        JOIN pg_catalog.pg_class AS tbl ON tbl.oid = att.attrelid
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = tbl.relnamespace
        LEFT JOIN pg_catalog.pg_attrdef AS def
          ON def.adrelid = tbl.oid AND def.adnum = att.attnum
        WHERE tbl.relkind IN ('r', 'p')
          AND att.attnum > 0
          AND NOT att.attisdropped
          AND ns.nspname <> 'information_schema'
          AND ns.nspname NOT LIKE 'pg_%'
        ORDER BY ns.nspname, tbl.relname, att.attnum
        """
    ).fetchall()
    constraints = connection.execute(
        """
        SELECT ns.nspname AS table_schema, tbl.relname AS table_name,
               con.conname AS constraint_name, con.contype AS constraint_type,
               pg_catalog.pg_get_constraintdef(con.oid, true) AS definition,
               con.convalidated AS validated
        FROM pg_catalog.pg_constraint AS con
        JOIN pg_catalog.pg_class AS tbl ON tbl.oid = con.conrelid
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = tbl.relnamespace
        WHERE ns.nspname <> 'information_schema'
          AND ns.nspname NOT LIKE 'pg_%'
        ORDER BY ns.nspname, tbl.relname, con.conname
        """
    ).fetchall()
    indexes = connection.execute(
        """
        SELECT ns.nspname AS table_schema, tbl.relname AS table_name,
               idx.relname AS index_name,
               pg_catalog.pg_get_indexdef(ind.indexrelid) AS definition,
               ind.indisunique AS is_unique,
               ind.indisvalid AS is_valid,
               ind.indisready AS is_ready
        FROM pg_catalog.pg_index AS ind
        JOIN pg_catalog.pg_class AS tbl ON tbl.oid = ind.indrelid
        JOIN pg_catalog.pg_class AS idx ON idx.oid = ind.indexrelid
        JOIN pg_catalog.pg_namespace AS ns ON ns.oid = tbl.relnamespace
        WHERE ns.nspname <> 'information_schema'
          AND ns.nspname NOT LIKE 'pg_%'
        ORDER BY ns.nspname, tbl.relname, idx.relname
        """
    ).fetchall()
    return {
        "tables": [dict(row) for row in tables],
        "columns": [dict(row) for row in columns],
        "constraints": [dict(row) for row in constraints],
        "indexes": [dict(row) for row in indexes],
    }


def collect_database_snapshot(
    connection: psycopg.Connection, expected_database: str, label: str
) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    with connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        read_only = connection.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"]
        if str(read_only).lower() not in {"on", "true", "1"}:
            raise RuntimeError(f"{label} transaction could not be confirmed read-only.")
        identity = connection.execute(
            """
            SELECT current_database() AS database,
                   current_user AS database_user,
                   current_setting('server_version') AS server_version
            """
        ).fetchone()
        validate_database(identity["database"], expected_database, label)
        snapshot = _catalog_snapshot(connection)
    return {**dict(identity), "transaction_read_only": str(read_only)}, snapshot


def _keyed(rows: list[dict[str, Any]], fields: tuple[str, ...]) -> dict[tuple[Any, ...], dict[str, Any]]:
    return {tuple(row[field] for field in fields): row for row in rows}


def compare_snapshots(
    source: dict[str, list[dict[str, Any]]],
    target: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    source_tables = _keyed(source["tables"], ("table_schema", "table_name"))
    target_tables = _keyed(target["tables"], ("table_schema", "table_name"))
    source_columns = _keyed(source["columns"], ("table_schema", "table_name", "column_name"))
    target_columns = _keyed(target["columns"], ("table_schema", "table_name", "column_name"))
    source_constraints = _keyed(source["constraints"], ("table_schema", "table_name", "constraint_name"))
    target_constraints = _keyed(target["constraints"], ("table_schema", "table_name", "constraint_name"))
    source_indexes = _keyed(source["indexes"], ("table_schema", "table_name", "index_name"))
    target_indexes = _keyed(target["indexes"], ("table_schema", "table_name", "index_name"))

    def missing(left: dict, right: dict) -> list[dict[str, Any]]:
        return [left[key] for key in sorted(left.keys() - right.keys())]

    def changed(left: dict, right: dict, fields: tuple[str, ...]) -> list[dict[str, Any]]:
        output = []
        for key in sorted(left.keys() & right.keys()):
            before, after = left[key], right[key]
            differences = {
                field: {"source": before.get(field), "target": after.get(field)}
                for field in fields
                if before.get(field) != after.get(field)
            }
            if differences:
                output.append({"key": list(key), "differences": differences})
        return output

    differences = {
        "tables_missing_in_target": missing(source_tables, target_tables),
        "tables_extra_in_target": missing(target_tables, source_tables),
        "columns_missing_in_target": missing(source_columns, target_columns),
        "columns_extra_in_target": missing(target_columns, source_columns),
        "column_definition_differences": changed(
            source_columns, target_columns,
            ("data_type", "not_null", "column_default", "identity_kind", "generated_kind"),
        ),
        "constraints_missing_in_target": missing(source_constraints, target_constraints),
        "constraints_extra_in_target": missing(target_constraints, source_constraints),
        "constraint_definition_differences": changed(
            source_constraints, target_constraints, ("constraint_type", "definition", "validated"),
        ),
        "indexes_missing_in_target": missing(source_indexes, target_indexes),
        "indexes_extra_in_target": missing(target_indexes, source_indexes),
        "index_definition_differences": changed(
            source_indexes, target_indexes, ("definition", "is_unique", "is_valid", "is_ready"),
        ),
    }
    counts = {name: len(rows) for name, rows in differences.items()}
    return {
        "schema_equal": not any(counts.values()),
        "difference_counts": counts,
        "differences": differences,
    }


def build_report(
    source_identity: dict[str, Any],
    source_snapshot: dict[str, list[dict[str, Any]]],
    target_identity: dict[str, Any],
    target_snapshot: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    comparison = compare_snapshots(source_snapshot, target_snapshot)
    return {
        "audit_mode": "read_only_postgres_schema_comparison",
        "source": source_identity,
        "target": target_identity,
        "transaction_read_only": {
            "source": source_identity["transaction_read_only"],
            "target": target_identity["transaction_read_only"],
        },
        "summary": {
            "source_table_count": len(source_snapshot["tables"]),
            "target_table_count": len(target_snapshot["tables"]),
            "source_column_count": len(source_snapshot["columns"]),
            "target_column_count": len(target_snapshot["columns"]),
            "source_constraint_count": len(source_snapshot["constraints"]),
            "target_constraint_count": len(target_snapshot["constraints"]),
            "source_index_count": len(source_snapshot["indexes"]),
            "target_index_count": len(target_snapshot["indexes"]),
            "schema_equal": comparison["schema_equal"],
            "difference_counts": comparison["difference_counts"],
        },
        "differences": comparison["differences"],
        "limitations": [
            "Only PostgreSQL catalog metadata is compared; application row values are never queried.",
            "The comparison does not prove data correctness, migration semantics, application behavior or deployment readiness.",
            "Column default expressions are compared as PostgreSQL catalog text and may need human interpretation.",
            "Both connections run in read-only transactions; no DDL or DML is executed.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="postgres-schema-comparison.json")
    args = parser.parse_args()
    try:
        config = get_compare_config()
        with psycopg.connect(config["POSTGRES_SCHEMA_COMPARE_SOURCE_URL"], row_factory=dict_row) as source_conn:
            source_identity, source_snapshot = collect_database_snapshot(
                source_conn, config["POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE"], "Source"
            )
        with psycopg.connect(config["POSTGRES_SCHEMA_COMPARE_TARGET_URL"], row_factory=dict_row) as target_conn:
            target_identity, target_snapshot = collect_database_snapshot(
                target_conn, config["POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE"], "Target"
            )
        report = build_report(source_identity, source_snapshot, target_identity, target_snapshot)
        output = Path(args.output)
        output.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        print(f"Read-only schema comparison written to {output}")
        print(json.dumps(report["summary"], sort_keys=True))
        return 0 if report["summary"]["schema_equal"] else 1
    except Exception as exc:
        print(f"Schema comparison failed ({type(exc).__name__}). Check the dedicated connection settings and expected database names.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
