from app.core.sql.connectors.base import BaseConnector
from app.core.sql.connectors.mssql import MSSQLConnector
from app.core.sql.connectors.mysql import MySQLConnector
from app.core.sql.connectors.postgres import PostgresConnector
from app.models import DataSource, DbType
from app.core.encryption import decrypt_value


def get_connector_for_data_source(ds: DataSource) -> BaseConnector:
    password = decrypt_value(ds.password_enc)
    db_type = ds.db_type.value if hasattr(ds.db_type, "value") else ds.db_type
    kwargs = dict(
        host=ds.host,
        port=ds.port,
        database=ds.database,
        username=ds.username,
        password=password,
        ssl_mode=ds.ssl_mode,
        extra_options=ds.extra_options or {},
    )
    if db_type in ("postgres", "supabase"):
        if db_type == "supabase":
            kwargs["ssl_mode"] = "require"
        return PostgresConnector(**kwargs)
    if db_type == "mysql":
        return MySQLConnector(**kwargs)
    if db_type == "mssql":
        return MSSQLConnector(**kwargs)
    raise ValueError(f"Unsupported database type: {db_type}")


def get_connector(
    db_type: str,
    host: str,
    port: int,
    database: str,
    username: str,
    password: str,
    ssl_mode: str = "prefer",
    extra_options: dict | None = None,
) -> BaseConnector:
    kwargs = dict(
        host=host,
        port=port,
        database=database,
        username=username,
        password=password,
        ssl_mode=ssl_mode,
        extra_options=extra_options or {},
    )
    if db_type in ("postgres", "supabase"):
        if db_type == "supabase":
            kwargs["ssl_mode"] = "require"
        return PostgresConnector(**kwargs)
    if db_type == "mysql":
        return MySQLConnector(**kwargs)
    if db_type == "mssql":
        return MSSQLConnector(**kwargs)
    raise ValueError(f"Unsupported database type: {db_type}")
