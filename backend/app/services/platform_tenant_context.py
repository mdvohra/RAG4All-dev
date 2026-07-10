import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant, TenantStatus


async def get_tenant_for_platform_admin(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if tenant.is_system:
        raise HTTPException(status_code=403, detail="Cannot manage system tenant")
    return tenant


def tenant_status_value(tenant: Tenant) -> str:
    return tenant.status.value if isinstance(tenant.status, TenantStatus) else str(tenant.status)


def tenant_to_summary(tenant: Tenant) -> dict[str, Any]:
    return {
        "id": str(tenant.id),
        "name": tenant.name,
        "site_url": tenant.site_url,
        "widget_key": tenant.widget_key,
        "status": tenant_status_value(tenant),
        "onboarding_complete": bool((tenant.settings or {}).get("onboarding_complete")),
        "created_at": tenant.created_at.isoformat() if tenant.created_at else None,
    }
