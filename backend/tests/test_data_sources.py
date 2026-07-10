"""Unit tests for SQL validator and schema helpers."""

import pytest

from app.core.sql.introspection import build_schema_text, build_snapshot_json
from app.core.sql.connectors.base import ColumnInfo, RelationInfo, SchemaInfo, TableInfo
from app.core.sql.connectors.factory import get_connector
from app.core.sql.validator import validate_sql


@pytest.mark.parametrize(
    "sql,expected_ok",
    [
        ("SELECT id, name FROM users", True),
        ("WITH cte AS (SELECT 1) SELECT * FROM cte", True),
        ("DELETE FROM users", False),
        ("SELECT 1; DROP TABLE users", False),
        ("INSERT INTO users VALUES (1)", False),
        ("", False),
    ],
)
def test_validate_sql(sql: str, expected_ok: bool):
    ok, _ = validate_sql(sql)
    assert ok is expected_ok


def test_build_schema_text():
    schema = SchemaInfo(
        tables=[
            TableInfo(
                schema_name="public",
                table_name="orders",
                columns=[
                    ColumnInfo(name="id", data_type="integer", is_primary_key=True),
                    ColumnInfo(name="total", data_type="numeric"),
                ],
            )
        ],
        relations=[
            RelationInfo(
                from_schema="public",
                from_table="orders",
                from_column="user_id",
                to_schema="public",
                to_table="users",
                to_column="id",
            )
        ],
    )
    text = build_schema_text(schema)
    assert "orders" in text
    assert "user_id" in text
    snap = build_snapshot_json(schema)
    assert snap["schema_text"]
    assert len(snap["tables"]) == 1


def test_connector_factory_postgres():
    conn = get_connector("postgres", "localhost", 5432, "db", "user", "pass")
    assert conn.dialect == "postgresql"


def test_connector_factory_supabase():
    conn = get_connector("supabase", "localhost", 5432, "db", "user", "pass")
    assert conn.ssl_mode == "require"
