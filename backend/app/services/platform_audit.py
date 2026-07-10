import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PlatformAuditLog, User


async def log_platform_action(
    db: AsyncSession,
    admin: User,
    action: str,
    *,
    target_tenant_id: uuid.UUID | None = None,
    target_resource: str | None = None,
    payload: dict[str, Any] | None = None,
) -> PlatformAuditLog:
    entry = PlatformAuditLog(
        admin_user_id=admin.id,
        action=action,
        target_tenant_id=target_tenant_id,
        target_resource=target_resource,
        payload=payload or {},
    )
    db.add(entry)
    await db.flush()
    return entry
