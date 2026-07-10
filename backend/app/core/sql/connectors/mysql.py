import time
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text

from app.core.sql.connectors.base import BaseConnector, ColumnInfo, QueryResult, RelationInfo, SchemaInfo, TableInfo


class MySQLConnector(BaseConnector):
    db_type = "mysql"
    dialect = "mysql"

    def _sync_url(self) -> str:
        return (
            f"mysql+pymysql://{quote_plus(self.username)}:{quote_plus(self.password)}"
            f"@{self.host}:{self.port}/{quote_plus(self.database)}"
        )

    def _engine(self):
        return create_engine(self._sync_url(), pool_pre_ping=True)

    def test_connection(self) -> tuple[bool, str]:
        try:
            with self._engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, "Connected successfully"
        except Exception as e:
            return False, str(e)

    def introspect_schema(self) -> SchemaInfo:
        engine = self._engine()
        inspector = inspect(engine)
        info = SchemaInfo()
        schema_name = self.database

        for table_name in inspector.get_table_names():
            pk_cols = set(inspector.get_pk_constraint(table_name).get("constrained_columns") or [])
            columns = []
            for col in inspector.get_columns(table_name):
                columns.append(
                    ColumnInfo(
                        name=col["name"],
                        data_type=str(col.get("type", "unknown")),
                        is_nullable=col.get("nullable", True),
                        is_primary_key=col["name"] in pk_cols,
                    )
                )
            info.tables.append(TableInfo(schema_name=schema_name, table_name=table_name, columns=columns))

        for table_name in inspector.get_table_names():
            for fk in inspector.get_foreign_keys(table_name):
                ref_table = fk.get("referred_table")
                if not ref_table:
                    continue
                for local_col, remote_col in zip(
                    fk.get("constrained_columns") or [],
                    fk.get("referred_columns") or [],
                ):
                    info.relations.append(
                        RelationInfo(
                            from_schema=schema_name,
                            from_table=table_name,
                            from_column=local_col,
                            to_schema=schema_name,
                            to_table=ref_table,
                            to_column=remote_col,
                            relation_type="fk",
                        )
                    )
        return info

    def execute_readonly(self, sql: str, max_rows: int = 500, timeout_sec: int = 30) -> QueryResult:
        start = time.perf_counter()
        limited_sql = sql.rstrip(";")
        if "limit" not in limited_sql.lower():
            limited_sql = f"{limited_sql} LIMIT {max_rows}"
        with self._engine().connect() as conn:
            result = conn.execute(text(limited_sql))
            columns = list(result.keys())
            rows_raw = result.fetchall()
            rows = [dict(zip(columns, row)) for row in rows_raw[:max_rows]]
            for row in rows:
                for k, v in row.items():
                    if hasattr(v, "isoformat"):
                        row[k] = v.isoformat()
                    elif not isinstance(v, (str, int, float, bool, type(None))):
                        row[k] = str(v)
        elapsed = (time.perf_counter() - start) * 1000
        return QueryResult(columns=columns, rows=rows, row_count=len(rows), execution_ms=elapsed)
