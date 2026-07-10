"""Tenant API key resolution — multi-tenant uses only keys from setup/settings."""


class TenantApiKeyRequired(Exception):
    """Raised when a tenant has not configured a required LLM/embedding API key."""

    def __init__(self, message: str = "AI API key is not configured. Add it in Settings → AI."):
        super().__init__(message)


def uses_tenant_only_keys() -> bool:
    from app.config import settings

    return settings.deployment_mode == "multi_tenant"


def tenant_requires_api_key(tenant, provider: str | None = None) -> bool:
    from app.core.tenant_config import tenant_llm_provider

    if not tenant:
        return False
    p = provider or tenant_llm_provider(tenant)
    return p not in ("ollama",)


def require_tenant_llm_key(tenant, provider: str | None = None) -> None:
    from app.core.tenant_config import tenant_has_llm_api_key, tenant_llm_provider

    if not tenant or not uses_tenant_only_keys():
        return
    p = provider or tenant_llm_provider(tenant)
    if p == "ollama":
        return
    if not tenant_has_llm_api_key(tenant):
        raise TenantApiKeyRequired(
            f"Add your {p} API key in Settings → AI (or finish setup) before using chat."
        )


def require_tenant_embedding_key(tenant) -> None:
    from app.core.tenant_config import tenant_embedding_provider, tenant_has_embedding_api_key

    if not tenant or not uses_tenant_only_keys():
        return
    provider = tenant_embedding_provider(tenant)
    if provider == "ollama":
        return
    if not tenant_has_embedding_api_key(tenant):
        raise TenantApiKeyRequired(
            f"Add your {provider} API key in Settings → AI before uploading or searching documents."
        )
