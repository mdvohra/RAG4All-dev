from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DashboardTenantDep, CurrentUserDep
from app.core.llm.probe import probe_llm
from app.core.tenant_config import (
    get_widget_config_for_tenant,
    public_settings_view,
    tenant_llm_api_key,
    tenant_llm_model,
    tenant_llm_provider,
)
from app.database import get_db
from app.models import Tenant, User
from app.services.tenant_overview import get_tenant_overview
from app.services.tenant_settings import update_tenant_settings

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class SettingsUpdate(BaseModel):
    site_url: str | None = None
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    embedding_provider: str | None = None
    embedding_model: str | None = None
    embedding_api_key: str | None = None
    widget_title: str | None = None
    widget_primary_color: str | None = None
    widget_position: str | None = None
    welcome_message: str | None = None
    starter_questions: list[str] | None = None
    company_context: str | None = None
    general_chat_enabled: bool | None = None
    onboarding_complete: bool | None = None


class LLMTestBody(BaseModel):
    provider: str = "openai"
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    message: str = "Say hello in one short sentence."


@router.get("/overview")
async def get_overview(tenant: Tenant = DashboardTenantDep, db: AsyncSession = Depends(get_db)):
    return await get_tenant_overview(db, tenant)


@router.get("/settings")
async def get_settings(tenant: Tenant = DashboardTenantDep):
    return public_settings_view(tenant)


@router.put("/settings")
async def update_settings(
    body: SettingsUpdate,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    data = body.model_dump(exclude_unset=True)
    return await update_tenant_settings(db, tenant, data)


@router.post("/settings/llm/test")
async def test_llm_settings(body: LLMTestBody, tenant: Tenant = DashboardTenantDep):
    api_key = body.api_key or tenant_llm_api_key(tenant)
    if not api_key:
        return {"ok": False, "error": "API key is required. Enter your key above and save, or paste it here to test."}
    model = body.model or tenant_llm_model(tenant)
    return await probe_llm(
        provider=body.provider,
        message=body.message,
        api_key=api_key,
        model=model,
        base_url=body.base_url,
    )


@router.get("/keys")
async def get_keys(tenant: Tenant = DashboardTenantDep, user: User = CurrentUserDep):
    api_public = get_widget_config_for_tenant(tenant)
    return {
        "widget_key": tenant.widget_key,
        "api_url_note": "API key is shown once at signup; use dashboard JWT for management.",
        "widget_config": api_public,
        "email": user.email,
    }


@router.get("/widget-config")
async def widget_config_preview(tenant: Tenant = DashboardTenantDep):
    return get_widget_config_for_tenant(tenant)
