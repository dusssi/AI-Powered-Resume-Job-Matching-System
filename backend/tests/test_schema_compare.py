import pytest

from backend.scripts.compare_postgres_schemas_readonly import (
    compare_snapshots,
    get_compare_config,
)


def _snapshot():
    return {
        "tables": [{"table_schema": "public", "table_name": "users", "relation_kind": "r"}],
        "columns": [{
            "table_schema": "public", "table_name": "users", "column_name": "id",
            "data_type": "integer", "not_null": True, "column_default": "nextval('users_id_seq'::regclass)",
            "identity_kind": "", "generated_kind": "",
        }],
        "constraints": [{
            "table_schema": "public", "table_name": "users", "constraint_name": "users_pkey",
            "constraint_type": "p", "definition": "PRIMARY KEY (id)", "validated": True,
        }],
        "indexes": [{
            "table_schema": "public", "table_name": "users", "index_name": "users_pkey",
            "definition": "CREATE UNIQUE INDEX users_pkey ON public.users USING btree (id)",
            "is_unique": True, "is_valid": True, "is_ready": True,
        }],
    }


def test_identical_catalog_snapshots_have_no_schema_differences():
    snapshot = _snapshot()
    result = compare_snapshots(snapshot, snapshot)
    assert result["schema_equal"] is True
    assert all(value == 0 for value in result["difference_counts"].values())


def test_schema_comparison_reports_missing_objects_and_definition_drift():
    source = _snapshot()
    target = _snapshot()
    target["tables"] = []
    target["columns"][0]["data_type"] = "bigint"
    target["constraints"][0]["validated"] = False
    target["indexes"][0]["is_valid"] = False
    target["indexes"].append({
        "table_schema": "public", "table_name": "users", "index_name": "users_extra_idx",
        "definition": "CREATE INDEX users_extra_idx ON public.users USING btree (id)",
        "is_unique": False, "is_valid": True, "is_ready": True,
    })

    result = compare_snapshots(source, target)
    assert result["schema_equal"] is False
    assert result["difference_counts"]["tables_missing_in_target"] == 1
    assert result["difference_counts"]["column_definition_differences"] == 1
    assert result["difference_counts"]["constraint_definition_differences"] == 1
    assert result["difference_counts"]["index_definition_differences"] == 1
    assert result["difference_counts"]["indexes_extra_in_target"] == 1


def test_schema_compare_requires_both_dedicated_urls_and_database_names():
    with pytest.raises(RuntimeError, match="Missing required schema comparison configuration"):
        get_compare_config({})
    config = get_compare_config({
        "POSTGRES_SCHEMA_COMPARE_SOURCE_URL": "postgresql://source",
        "POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE": "reference_db",
        "POSTGRES_SCHEMA_COMPARE_TARGET_URL": "postgresql://target",
        "POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE": "audit_db",
    })
    assert config["POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE"] == "reference_db"
    assert config["POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE"] == "audit_db"
