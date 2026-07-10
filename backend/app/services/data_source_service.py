from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value, encrypt_value
from app.core.sql.connectors.factory import get_connector
from app.models import (
    ConnectionStatus,
    DataSource,
    DbType,
    SchemaColumn,
    SchemaRelation,
    SchemaSnapshot,
    SchemaTable,
    Tenant,
)


def data_source_to_public(ds: DataSource | None) -> dict | None:
    if not ds:
        return None
    return {
        "id": str(ds.id),
        "name": ds.name,
        "db_type": ds.db_type.value if hasattr(ds.db_type, "value") else ds.db_type,
        "host": ds.host,
        "port": ds.port,
        "database": ds.database,
        "username": ds.username,
        "password_set": bool(ds.password_enc),
        "ssl_mode": ds.ssl_mode,
        "extra_options": ds.extra_options or {},
        "connection_status": ds.connection_status.value
        if hasattr(ds.connection_status, "value")
        else ds.connection_status,
        "last_tested_at": ds.last_tested_at.isoformat() if ds.last_tested_at else None,
        "last_synced_at": ds.last_synced_at.isoformat() if ds.last_synced_at else None,
        "sync_error": ds.sync_error,
        "is_active": ds.is_active,
    }


async def get_tenant_data_source(db: AsyncSession, tenant_id) -> DataSource | None:
    result = await db.execute(select(DataSource).where(DataSource.tenant_id == tenant_id))
    return result.scalar_one_or_none()


async def get_schema_stats(db: AsyncSession, ds_id) -> dict:
    tables_q = await db.execute(
        select(func.count()).select_from(SchemaTable).where(SchemaTable.data_source_id == ds_id)
    )
    tables = tables_q.scalar() or 0
    cols_q = await db.execute(
        select(func.count())
        .select_from(SchemaColumn)
        .join(SchemaTable, SchemaColumn.table_id == SchemaTable.id)
        .where(SchemaTable.data_source_id == ds_id)
    )
    columns = cols_q.scalar() or 0
    rels_q = await db.execute(
        select(func.count()).select_from(SchemaRelation).where(SchemaRelation.data_source_id == ds_id)
    )
    relations = rels_q.scalar() or 0
    return {"tables": tables, "columns": columns, "relations": relations}


async def upsert_data_source(
    db: AsyncSession,
    tenant: Tenant,
    data: dict,
    existing: DataSource | None = None,
) -> DataSource:
    password = data.get("password")
    if existing:
        ds = existing
        ds.name = data.get("name", ds.name)
        ds.db_type = DbType(data.get("db_type", ds.db_type.value))
        ds.host = data["host"]
        ds.port = data["port"]
        ds.database = data["database"]
        ds.username = data["username"]
        if password:
            ds.password_enc = encrypt_value(password)
        ds.ssl_mode = data.get("ssl_mode", ds.ssl_mode)
        ds.extra_options = data.get("extra_options", ds.extra_options or {})
    else:
        if not password:
            raise ValueError("Password is required for new data source")
        ds = DataSource(
            tenant_id=tenant.id,
            name=data.get("name", "Default"),
            db_type=DbType(data.get("db_type", "postgres")),
            host=data["host"],
            port=data["port"],
            database=data["database"],
            username=data["username"],
            password_enc=encrypt_value(password),
            ssl_mode=data.get("ssl_mode", "prefer"),
            extra_options=data.get("extra_options", {}),
        )
        db.add(ds)
    await db.flush()
    return ds


async def test_data_source_connection(ds: DataSource) -> tuple[bool, str]:
    from app.core.sql.connectors.factory import get_connector_for_data_source

    connector = get_connector_for_data_source(ds)
    return connector.test_connection()


async def test_connection_params(data: dict) -> tuple[bool, str]:
    connector = get_connector(
        db_type=data.get("db_type", "postgres"),
        host=data["host"],
        port=data["port"],
        database=data["database"],
        username=data["username"],
        password=data["password"],
        ssl_mode=data.get("ssl_mode", "prefer"),
        extra_options=data.get("extra_options"),
    )
    return connector.test_connection()


async def delete_data_source(db: AsyncSession, ds: DataSource) -> None:
    await db.delete(ds)
    await db.flush()
