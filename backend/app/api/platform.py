import json
import uuid
from datetime import datetime, timezone
from typing import Any

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dashboard import LLMTestBody, SettingsUpdate
from app.api.deps import PlatformAdminDep
from app.config import settings
from app.core.encryption import decrypt_value, encrypt_value
from app.core.llm.probe import probe_llm
from app.core.tenant_config import public_settings_view, tenant_llm_api_key, tenant_llm_model
from app.database import get_db
from app.models import (
    Collection,
    ConnectionStatus,
    Document,
    PlatformAuditLog,
    Tenant,
    User,
)
from app.parsers import SUPPORTED_EXTENSIONS, is_supported
from app.services.data_source_service import (
    data_source_to_public,
    delete_data_source,
    get_schema_stats,
    get_tenant_data_source,
    test_connection_params,
    test_data_source_connection,
    upsert_data_source,
)
from app.services.platform_analytics import get_platform_stats, get_tenant_stats
from app.services.platform_audit import log_platform_action
from app.services.platform_tenant_context import get_tenant_for_platform_admin, tenant_to_summary
from app.services.platform_tenant_service import (
    create_tenant_user,
    create_tenant_with_collection,
    delete_tenant,
    list_customer_tenants,
    reset_user_password,
    tenant_detail_out,
    update_tenant,
)
from app.services.schema_sync import sync_data_source_schema
from app.services.storage import get_minio_client, upload_document_bytes
from app.services.tenant_overview import get_tenant_overview
from app.services.tenant_settings import update_tenant_settings
from app.api.collections import CollectionOut, DocumentOut, document_to_out

router = APIRouter(prefix="/platform", tags=["platform"], dependencies=[PlatformAdminDep])


class TenantCreateBody(BaseModel):
    name: str
    site_url: str | None = None


class TenantUpdateBody(BaseModel):
    name: str | None = None
    site_url: str | None = None
    status: str | None = None


class UserCreateBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    tenant_id: uuid.UUID


class UserPasswordBody(BaseModel):
    password: str = Field(min_length=8)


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


@router.get("/stats")
async def platform_stats(db: AsyncSession = Depends(get_db)):
    return await get_platform_stats(db)


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlatformAuditLog).order_by(PlatformAuditLog.created_at.desc()).limit(limit).offset(offset)
    )
    logs = result.scalars().all()
    return [
        {
            "id": str(log.id),
            "admin_user_id": str(log.admin_user_id),
            "action": log.action,
            "target_tenant_id": str(log.target_tenant_id) if log.target_tenant_id else None,
            "target_resource": log.target_resource,
            "payload": log.payload,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]


@router.get("/tenants")
async def list_tenants(db: AsyncSession = Depends(get_db)):
    tenants = await list_customer_tenants(db)
    out = []
    for tenant in tenants:
        summary = tenant_to_summary(tenant)
        summary["stats"] = await get_tenant_stats(db, tenant.id)
        out.append(summary)
    return out


@router.post("/tenants")
async def create_tenant(
    body: TenantCreateBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant, api_key = await create_tenant_with_collection(db, name=body.name, site_url=body.site_url)
    await log_platform_action(
        db, admin, "tenant.create", target_tenant_id=tenant.id, payload={"name": body.name}
    )
    await db.commit()
    return tenant_detail_out(tenant, await get_tenant_stats(db, tenant.id), api_key=api_key)


@router.get("/tenants/{tenant_id}")
async def get_tenant(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    return tenant_detail_out(tenant, await get_tenant_stats(db, tenant.id))


@router.patch("/tenants/{tenant_id}")
async def patch_tenant(
    tenant_id: uuid.UUID,
    body: TenantUpdateBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    tenant = await update_tenant(
        db,
        tenant,
        name=body.name,
        site_url=body.site_url,
        status=body.status,
    )
    await log_platform_action(
        db,
        admin,
        "tenant.update",
        target_tenant_id=tenant.id,
        payload=body.model_dump(exclude_unset=True),
    )
    await db.commit()
    return tenant_detail_out(tenant, await get_tenant_stats(db, tenant.id))


@router.delete("/tenants/{tenant_id}")
async def remove_tenant(
    tenant_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    name = tenant.name
    await delete_tenant(db, tenant)
    await log_platform_action(
        db, admin, "tenant.delete", target_tenant_id=tenant_id, payload={"name": name}
    )
    await db.commit()
    return {"deleted": True}


@router.get("/tenants/{tenant_id}/overview")
async def tenant_overview(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    return await get_tenant_overview(db, tenant)


@router.get("/tenants/{tenant_id}/settings")
async def get_tenant_settings(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    return public_settings_view(tenant)


@router.put("/tenants/{tenant_id}/settings")
async def put_tenant_settings(
    tenant_id: uuid.UUID,
    body: SettingsUpdate,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    data = body.model_dump(exclude_unset=True)
    result = await update_tenant_settings(db, tenant, data)
    await log_platform_action(
        db, admin, "tenant.settings.update", target_tenant_id=tenant.id, payload={"keys": list(data.keys())}
    )
    await db.commit()
    return result


@router.post("/tenants/{tenant_id}/settings/llm/test")
async def test_tenant_llm(tenant_id: uuid.UUID, body: LLMTestBody, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    api_key = body.api_key or tenant_llm_api_key(tenant)
    if not api_key:
        return {"ok": False, "error": "API key is required"}
    model = body.model or tenant_llm_model(tenant)
    return await probe_llm(
        provider=body.provider,
        message=body.message,
        api_key=api_key,
        model=model,
        base_url=body.base_url,
    )


@router.get("/tenants/{tenant_id}/collections", response_model=list[CollectionOut])
async def list_tenant_collections(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    result = await db.execute(select(Collection).where(Collection.tenant_id == tenant.id))
    return result.scalars().all()


@router.post("/tenants/{tenant_id}/collections/{collection_id}/documents", response_model=DocumentOut)
async def upload_tenant_document(
    tenant_id: uuid.UUID,
    collection_id: uuid.UUID,
    file: UploadFile = File(...),
    metadata: str = Form("{}"),
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    result = await db.execute(
        select(Collection).where(Collection.id == collection_id, Collection.tenant_id == tenant.id)
    )
    col = result.scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb}MB")

    filename = file.filename or "upload"
    if not is_supported(filename):
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(status_code=415, detail=f"Unsupported file type. Supported: {supported}")

    meta = json.loads(metadata) if metadata else {}
    doc = await upload_document_bytes(db, col.id, tenant.id, filename, data, meta)

    redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    await redis.enqueue_job("enqueue_document", str(doc.id))
    await redis.close()

    await log_platform_action(
        db,
        admin,
        "document.upload",
        target_tenant_id=tenant.id,
        target_resource=str(doc.id),
        payload={"filename": filename},
    )
    await db.commit()
    return document_to_out(doc)


@router.get("/tenants/{tenant_id}/collections/{collection_id}/documents", response_model=list[DocumentOut])
async def list_tenant_documents(
    tenant_id: uuid.UUID,
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    result = await db.execute(
        select(Document)
        .join(Collection)
        .where(Collection.id == collection_id, Collection.tenant_id == tenant.id)
        .order_by(Document.created_at.desc())
    )
    return [document_to_out(d) for d in result.scalars().all()]


@router.delete("/tenants/{tenant_id}/documents/{document_id}")
async def delete_tenant_document(
    tenant_id: uuid.UUID,
    document_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    result = await db.execute(
        select(Document)
        .join(Collection)
        .where(Document.id == document_id, Collection.tenant_id == tenant.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        client = get_minio_client()
        client.remove_object(settings.minio_bucket, doc.minio_path)
    except Exception:
        pass

    filename = doc.filename
    await db.delete(doc)
    await log_platform_action(
        db,
        admin,
        "document.delete",
        target_tenant_id=tenant.id,
        target_resource=str(document_id),
        payload={"filename": filename},
    )
    await db.commit()
    return {"deleted": True}


async def _get_tenant_ds(db: AsyncSession, tenant: Tenant):
    ds = await get_tenant_data_source(db, tenant.id)
    if not ds:
        raise HTTPException(status_code=404, detail="No data source configured")
    return ds


@router.get("/tenants/{tenant_id}/data-sources")
async def get_tenant_data_source_endpoint(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    ds = await get_tenant_data_source(db, tenant.id)
    if not ds:
        return {"data_source": None, "schema_stats": None}
    stats = await get_schema_stats(db, ds.id)
    return {"data_source": data_source_to_public(ds), "schema_stats": stats}


@router.put("/tenants/{tenant_id}/data-sources")
async def put_tenant_data_source(
    tenant_id: uuid.UUID,
    body: DataSourceBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    existing = await get_tenant_data_source(db, tenant.id)
    try:
        ds = await upsert_data_source(db, tenant, body.model_dump(), existing)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await log_platform_action(db, admin, "data_source.update", target_tenant_id=tenant.id)
    await db.commit()
    await db.refresh(ds)
    return {"data_source": data_source_to_public(ds)}


@router.post("/tenants/{tenant_id}/data-sources/test")
async def test_tenant_data_source(
    tenant_id: uuid.UUID,
    body: DataSourceBody,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    existing = await get_tenant_data_source(db, tenant.id)
    data = body.model_dump()
    if not data.get("password") and existing:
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
            if body.password:
                existing.password_enc = encrypt_value(body.password)
        await db.commit()
    return {"ok": ok, "message": message}


@router.post("/tenants/{tenant_id}/data-sources/sync")
async def sync_tenant_data_source(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    ds = await _get_tenant_ds(db, tenant)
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


@router.delete("/tenants/{tenant_id}/data-sources")
async def remove_tenant_data_source(
    tenant_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    ds = await _get_tenant_ds(db, tenant)
    await delete_data_source(db, ds)
    await log_platform_action(db, admin, "data_source.delete", target_tenant_id=tenant.id)
    await db.commit()
    return {"ok": True}


@router.get("/users")
async def list_users(
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User, Tenant.name)
        .join(Tenant, User.tenant_id == Tenant.id)
        .where(User.is_platform_admin.is_(False))
        .order_by(User.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = []
    for user, tenant_name in result.all():
        rows.append(
            {
                "id": str(user.id),
                "email": user.email,
                "tenant_id": str(user.tenant_id),
                "tenant_name": tenant_name,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            }
        )
    return rows


@router.get("/tenants/{tenant_id}/users")
async def list_tenant_users(tenant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    result = await db.execute(
        select(User).where(User.tenant_id == tenant.id, User.is_platform_admin.is_(False))
    )
    users = result.scalars().all()
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


@router.post("/users")
async def create_user(
    body: UserCreateBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    tenant = await get_tenant_for_platform_admin(db, body.tenant_id)
    try:
        user = await create_tenant_user(db, tenant_id=tenant.id, email=body.email, password=body.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await log_platform_action(
        db,
        admin,
        "user.create",
        target_tenant_id=tenant.id,
        target_resource=str(user.id),
        payload={"email": user.email},
    )
    await db.commit()
    return {"id": str(user.id), "email": user.email, "tenant_id": str(tenant.id)}


@router.patch("/users/{user_id}")
async def patch_user_password(
    user_id: uuid.UUID,
    body: UserPasswordBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.is_platform_admin:
        raise HTTPException(status_code=404, detail="User not found")
    await reset_user_password(db, user, body.password)
    await log_platform_action(
        db,
        admin,
        "user.password_reset",
        target_tenant_id=user.tenant_id,
        target_resource=str(user.id),
    )
    await db.commit()
    return {"ok": True}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.is_platform_admin:
        raise HTTPException(status_code=404, detail="User not found")
    email = user.email
    tenant_id = user.tenant_id
    await db.delete(user)
    await log_platform_action(
        db,
        admin,
        "user.delete",
        target_tenant_id=tenant_id,
        target_resource=str(user_id),
        payload={"email": email},
    )
    await db.commit()
    return {"deleted": True}
