import re

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import DML, Keyword

_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|EXEC|EXECUTE|CALL|MERGE)\b",
    re.IGNORECASE,
)


def validate_sql(sql: str) -> tuple[bool, str]:
    if not sql or not sql.strip():
        return False, "Empty SQL query"

    stripped = sql.strip().rstrip(";")
    if _FORBIDDEN.search(stripped):
        return False, "Only SELECT queries are allowed"

    parsed = sqlparse.parse(stripped)
    if len(parsed) != 1:
        return False, "Only a single SQL statement is allowed"

    stmt: Statement = parsed[0]
    first_token = _first_meaningful_token(stmt)
    if first_token != "SELECT" and first_token != "WITH":
        return False, "Only SELECT (or WITH ... SELECT) queries are allowed"

    inner = stripped.rstrip(";")
    if ";" in inner:
        return False, "Multiple statements are not allowed"

    return True, ""


def _first_meaningful_token(stmt: Statement) -> str:
    for token in stmt.tokens:
        if token.is_whitespace or token.ttype in (sqlparse.tokens.Comment, sqlparse.tokens.Comment.Multiline):
            continue
        if token.ttype is DML:
            return token.value.upper()
        if token.ttype is Keyword and token.value.upper() == "WITH":
            return "WITH"
        if hasattr(token, "value"):
            return token.value.upper()
    return ""
