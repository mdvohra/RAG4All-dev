from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm.probe import probe_llm
from app.core.tenant_config import (
    tenant_has_llm_api_key,
    tenant_llm_api_key,
    tenant_llm_model,
    tenant_llm_provider,
    tenant_onboarding_complete,
)
from app.models import Collection, Document, DocumentStatus, Tenant


async def get_tenant_overview(db: AsyncSession, tenant: Tenant) -> dict:
    col_result = await db.execute(
        select(Collection.id).where(Collection.tenant_id == tenant.id).limit(1)
    )
    col_id = col_result.scalar_one_or_none()
    docs_total = 0
    docs_ready = 0
    if col_id:
        total_q = await db.execute(
            select(func.count()).select_from(Document).where(Document.collection_id == col_id)
        )
        docs_total = total_q.scalar() or 0
        ready_q = await db.execute(
            select(func.count()).select_from(Document).where(
                Document.collection_id == col_id,
                Document.status == DocumentStatus.ready,
            )
        )
        docs_ready = ready_q.scalar() or 0

    llm_ok = tenant_has_llm_api_key(tenant)
    key = tenant_llm_api_key(tenant)
    if key:
        probe = await probe_llm(
            provider=tenant_llm_provider(tenant),
            message="Say hello in one short sentence.",
            api_key=key,
            model=tenant_llm_model(tenant),
        )
        llm_ok = probe.get("ok", False)

    return {
        "tenant_name": tenant.name,
        "site_url": tenant.site_url,
        "widget_key": tenant.widget_key,
        "onboarding_complete": tenant_onboarding_complete(tenant),
        "documents_total": docs_total,
        "documents_ready": docs_ready,
        "health": {
            "api": True,
            "llm": llm_ok,
        },
    }
