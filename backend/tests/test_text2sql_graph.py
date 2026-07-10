"""Tests for LangGraph text2sql helpers."""

from app.agents.text2sql_graph import _extract_sql


def test_extract_sql_strips_fences():
    raw = "```sql\nSELECT 1\n```"
    assert _extract_sql(raw) == "SELECT 1"


def test_extract_sql_plain():
    assert _extract_sql("SELECT id FROM users") == "SELECT id FROM users"
