from app.config import settings
from app.core.sql.connectors.base import BaseConnector, QueryResult
from app.core.sql.validator import validate_sql


class SQLExecutionError(Exception):
    pass


class SQLValidationError(Exception):
    pass


def execute_readonly_query(connector: BaseConnector, sql: str) -> QueryResult:
    ok, err = validate_sql(sql)
    if not ok:
        raise SQLValidationError(err)
    try:
        return connector.execute_readonly(
            sql,
            max_rows=settings.text2sql_max_rows,
            timeout_sec=settings.text2sql_query_timeout_sec,
        )
    except SQLValidationError:
        raise
    except Exception as e:
        raise SQLExecutionError(str(e)) from e
