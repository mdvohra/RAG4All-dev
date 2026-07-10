import secrets
import uuid

from sqlalchemy import select

from app.config import settings
from app.core.auth import hash_api_key, hash_password
from app.database import async_session
from app.models import Tenant, User


async def seed_platform_admin() -> None:
    email = (settings.platform_admin_email or "").strip().lower()
    password = settings.platform_admin_password or ""
    if not email or not password:
        return
    if settings.deployment_mode != "multi_tenant":
        return

    async with async_session() as db:
        result = await db.execute(select(Tenant).where(Tenant.is_system.is_(True)).limit(1))
        system_tenant = result.scalar_one_or_none()
        if not system_tenant:
            api_key = f"rag_{secrets.token_urlsafe(24)}"
            widget_key = f"wk_{secrets.token_urlsafe(16)}"
            system_tenant = Tenant(
                id=uuid.uuid4(),
                name="Platform",
                api_key_hash=hash_api_key(api_key),
                widget_key=widget_key,
                site_url=None,
                settings={},
                is_system=True,
            )
            db.add(system_tenant)
            await db.flush()
            print(f"Seed: created system tenant {system_tenant.id}")

        user_result = await db.execute(select(User).where(User.email == email))
        admin_user = user_result.scalar_one_or_none()
        password_hash = hash_password(password)
        if admin_user:
            admin_user.password_hash = password_hash
            admin_user.is_platform_admin = True
            admin_user.tenant_id = system_tenant.id
            print(f"Seed: updated platform admin {email}")
        else:
            admin_user = User(
                email=email,
                password_hash=password_hash,
                tenant_id=system_tenant.id,
                is_platform_admin=True,
            )
            db.add(admin_user)
            print(f"Seed: created platform admin {email}")

        await db.commit()
