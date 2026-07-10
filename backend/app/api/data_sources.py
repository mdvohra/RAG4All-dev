from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DashboardTenantDep, TenantDep
from app.models import ConnectionStatus, Tenant
from app.database import get_db
from app.services.data_source_service import (
    data_source_to_public,
    delete_data_source,
    get_schema_stats,
    get_tenant_data_source,
    test_connection_params,
    test_data_source_connection,
    upsert_data_source,
)
from app.services.schema_sync import sync_data_source_schema

router = APIRouter(prefix="/data-sources", tags=["data-sources"])


class DataSourceBody(BaseModel):
    name: str = "Default"
    db_type: str = "postgres"
    host: str
    port: int = 5432
    database: str
    username: str
    password: str | None = None
    ssl_mode: str = "prefer"
    extra_options: dict[str, Any] = Field(default_factory=dict)


async def _get_ds_or_404(db: AsyncSession, tenant: Tenant):
    ds = await get_tenant_data_source(db, tenant.id)
    if not ds:
        raise HTTPException(status_code=404, detail="No data source configured")
    return ds


@router.get("")
async def get_data_source(
    tenant: Tenant = TenantDep,
    db: AsyncSession = Depends(get_db),
):
    ds = await get_tenant_data_source(db, tenant.id)
    if not ds:
        return {"data_source": None, "schema_stats": None}
    stats = await get_schema_stats(db, ds.id)
    return {"data_source": data_source_to_public(ds), "schema_stats": stats}


@router.put("")
async def put_data_source(
    body: DataSourceBody,
    tenant: Tenant = TenantDep,
    db: AsyncSession = Depends(get_db),
):
    existing = await get_tenant_data_source(db, tenant.id)
    try:
        ds = await upsert_data_source(db, tenant, body.model_dump(), existing)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await db.commit()
    await db.refresh(ds)
    return {"data_source": data_source_to_public(ds)}


@router.post("/test")
async def test_data_source(
    body: DataSourceBody,
    tenant: Tenant = TenantDep,
    db: AsyncSession = Depends(get_db),
):
    existing = await get_tenant_data_source(db, tenant.id)
    data = body.model_dump()
    if not data.get("password") and existing:
        from app.core.encryption import decrypt_value
        data["password"] = decrypt_value(existing.password_enc)
    if not data.get("password"):
        raise HTTPException(status_code=400, detail="Password is required to test connection")
    ok, message = await test_connection_params(data)
    if existing and body.host == existing.host and body.database == existing.database:
        existing.connection_status = ConnectionStatus.connected if ok else ConnectionStatus.error
        existing.last_tested_at = datetime.now(timezone.utc)
        if not ok:
            existing.sync_error = message
        else:
            existing.sync_error = None
            # Persist password from a successful test so Text-to-SQL uses the same credentials.
            if body.password:
                from app.core.encryption import encrypt_value

                existing.password_enc = encrypt_value(body.password)
        await db.commit()
    return {"ok": ok, "message": message}


@router.post("/sync")
async def sync_schema(
    tenant: Tenant = TenantDep,
    db: AsyncSession = Depends(get_db),
):
    ds = await _get_ds_or_404(db, tenant)
    ok, msg = await test_data_source_connection(ds)
    if not ok:
        ds.connection_status = ConnectionStatus.error
        ds.sync_error = msg
        await db.commit()
        raise HTTPException(status_code=400, detail=f"Connection failed: {msg}")
    ds.connection_status = ConnectionStatus.connected
    try:
        stats = await sync_data_source_schema(db, ds)
        ds.connection_status = ConnectionStatus.connected
        await db.commit()
        return {"ok": True, **stats}
    except Exception as e:
        ds.sync_error = str(e)
        await db.commit()
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("")
async def remove_data_source(
    tenant: Tenant = TenantDep,
    db: AsyncSession = Depends(get_db),
):
    ds = await _get_ds_or_404(db, tenant)
    await delete_data_source(db, ds)
    await db.commit()
    return {"ok": True}


@router.put("/dashboard")
async def put_data_source_dashboard(
    body: DataSourceBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    existing = await get_tenant_data_source(db, tenant.id)
    try:
        ds = await upsert_data_source(db, tenant, body.model_dump(), existing)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await db.commit()
    await db.refresh(ds)
    return {"data_source": data_source_to_public(ds)}
