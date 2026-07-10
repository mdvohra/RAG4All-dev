import secrets
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import hash_api_key, hash_password
from app.models import Collection, Tenant, TenantStatus, User
from app.services.platform_tenant_context import tenant_to_summary


async def create_tenant_with_collection(
    db: AsyncSession,
    *,
    name: str,
    site_url: str | None = None,
) -> tuple[Tenant, str]:
    api_key = f"rag_{secrets.token_urlsafe(24)}"
    widget_key = f"wk_{secrets.token_urlsafe(16)}"
    tenant = Tenant(
        name=name,
        api_key_hash=hash_api_key(api_key),
        widget_key=widget_key,
        site_url=site_url,
        settings={"onboarding_complete": False},
        status=TenantStatus.active,
    )
    db.add(tenant)
    await db.flush()
    collection = Collection(tenant_id=tenant.id, name="Default", slug="default")
    db.add(collection)
    await db.flush()
    return tenant, api_key


async def list_customer_tenants(db: AsyncSession) -> list[Tenant]:
    result = await db.execute(
        select(Tenant).where(Tenant.is_system.is_(False)).order_by(Tenant.created_at.desc())
    )
    return list(result.scalars().all())


async def update_tenant(
    db: AsyncSession,
    tenant: Tenant,
    *,
    name: str | None = None,
    site_url: str | None = None,
    status: str | None = None,
) -> Tenant:
    if name is not None:
        tenant.name = name
    if site_url is not None:
        tenant.site_url = site_url
    if status is not None:
        tenant.status = TenantStatus(status)
    await db.flush()
    return tenant


async def delete_tenant(db: AsyncSession, tenant: Tenant) -> None:
    await db.delete(tenant)
    await db.flush()


def tenant_detail_out(tenant: Tenant, stats: dict[str, Any], api_key: str | None = None) -> dict[str, Any]:
    out = tenant_to_summary(tenant)
    out["stats"] = stats
    if api_key:
        out["api_key"] = api_key
    return out


async def create_tenant_user(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    email: str,
    password: str,
) -> User:
    existing = await db.execute(select(User).where(User.email == email.lower()))
    if existing.scalar_one_or_none():
        raise ValueError("Email already registered")
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        tenant_id=tenant_id,
    )
    db.add(user)
    await db.flush()
    return user


async def reset_user_password(db: AsyncSession, user: User, password: str) -> User:
    user.password_hash = hash_password(password)
    await db.flush()
    return user
