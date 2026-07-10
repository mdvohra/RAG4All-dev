import time
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL

from app.core.sql.connectors.base import BaseConnector, ColumnInfo, QueryResult, RelationInfo, SchemaInfo, TableInfo


class PostgresConnector(BaseConnector):
    db_type = "postgres"
    dialect = "postgresql"

    def _sync_url(self) -> str:
        ssl = self.ssl_mode if self.ssl_mode in ("require", "prefer", "disable") else "prefer"
        return (
            f"postgresql+psycopg2://{quote_plus(self.username)}:{quote_plus(self.password)}"
            f"@{self.host}:{self.port}/{quote_plus(self.database)}?sslmode={ssl}"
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
        schema_filter = self.extra_options.get("schema", "public")
        schemas = [schema_filter] if schema_filter else None
        inspector = inspect(engine)
        info = SchemaInfo()

        for schema_name in inspector.get_schema_names():
            if schemas and schema_name not in schemas:
                continue
            if schema_name in ("information_schema", "pg_catalog", "pg_toast"):
                continue
            for table_name in inspector.get_table_names(schema=schema_name):
                pk_cols = set(inspector.get_pk_constraint(table_name, schema=schema_name).get("constrained_columns") or [])
                columns = []
                for col in inspector.get_columns(table_name, schema=schema_name):
                    columns.append(
                        ColumnInfo(
                            name=col["name"],
                            data_type=str(col.get("type", "unknown")),
                            is_nullable=col.get("nullable", True),
                            is_primary_key=col["name"] in pk_cols,
                        )
                    )
                info.tables.append(
                    TableInfo(
                        schema_name=schema_name,
                        table_name=table_name,
                        columns=columns,
                    )
                )

        table_map = {(t.schema_name, t.table_name): t for t in info.tables}
        for schema_name in inspector.get_schema_names():
            if schemas and schema_name not in schemas:
                continue
            for table_name in inspector.get_table_names(schema=schema_name):
                for fk in inspector.get_foreign_keys(table_name, schema=schema_name):
                    ref_schema = fk.get("referred_schema") or schema_name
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
                                to_schema=ref_schema,
                                to_table=ref_table,
                                to_column=remote_col,
                                relation_type="fk",
                            )
                        )
        return info

    def execute_readonly(self, sql: str, max_rows: int = 500, timeout_sec: int = 30) -> QueryResult:
        start = time.perf_counter()
        engine = self._engine().execution_options(isolation_level="AUTOCOMMIT")
        with engine.connect() as conn:
            conn.execute(text(f"SET statement_timeout = '{timeout_sec * 1000}'"))
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows_raw = result.fetchmany(max_rows + 1)
            rows = [dict(zip(columns, row)) for row in rows_raw[:max_rows]]
            for row in rows:
                for k, v in row.items():
                    if hasattr(v, "isoformat"):
                        row[k] = v.isoformat()
                    elif not isinstance(v, (str, int, float, bool, type(None))):
                        row[k] = str(v)
        elapsed = (time.perf_counter() - start) * 1000
        return QueryResult(columns=columns, rows=rows, row_count=len(rows), execution_ms=elapsed)
