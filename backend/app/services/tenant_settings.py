from app.core.tenant_config import public_settings_view, settings_to_store
from app.models import Tenant


async def update_tenant_settings(db, tenant: Tenant, data: dict) -> dict:
    if "site_url" in data:
        tenant.site_url = data.pop("site_url")
    stored = settings_to_store(data)
    tenant.settings = {**(tenant.settings or {}), **stored}
    await db.flush()
    return public_settings_view(tenant)
