from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_ollama import ChatOllama

from app.config import settings
from app.core.tenant_config import (
    tenant_llm_api_key,
    tenant_llm_base_url,
    tenant_llm_model,
    tenant_llm_provider,
)
from app.core.tenant_keys import require_tenant_llm_key, TenantApiKeyRequired
from app.models import Tenant


def get_langchain_chat_model(tenant: Tenant | None, collection_slug: str | None = None) -> BaseChatModel:
    provider = tenant_llm_provider(tenant)
    if collection_slug and tenant is None:
        override = settings.collection_llm_provider(collection_slug)
        if override:
            provider = override
    model = tenant_llm_model(tenant)
    if collection_slug and tenant is None:
        override = settings.collection_llm_model(collection_slug)
        if override:
            model = override

    temperature = settings.llm_temperature
    max_tokens = settings.llm_max_tokens

    if provider == "ollama":
        return ChatOllama(
            model=model,
            base_url=settings.ollama_base_url,
            temperature=temperature,
        )

    require_tenant_llm_key(tenant, provider)

    if provider in ("openai", "openai_compatible", "custom"):
        key = tenant_llm_api_key(tenant, provider)
        if not key:
            raise TenantApiKeyRequired()
        base = tenant_llm_base_url(tenant) or (settings.llm_base_url if not tenant else None)
        kwargs: dict = {"model": model, "temperature": temperature, "max_tokens": max_tokens, "api_key": key}
        if base:
            kwargs["base_url"] = base
        return ChatOpenAI(**kwargs)

    if provider == "anthropic":
        key = tenant_llm_api_key(tenant, provider)
        if not key:
            raise TenantApiKeyRequired()
        return ChatAnthropic(model=model, api_key=key, temperature=temperature, max_tokens=max_tokens)

    if provider == "gemini":
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            key = tenant_llm_api_key(tenant, provider)
            if not key:
                raise TenantApiKeyRequired()
            return ChatGoogleGenerativeAI(model=model, google_api_key=key, temperature=temperature)
        except ImportError as e:
            raise TenantApiKeyRequired("Gemini support is not installed on this server.") from e

    key = tenant_llm_api_key(tenant, provider)
    if not key:
        raise TenantApiKeyRequired()
    return ChatOpenAI(model=model, api_key=key, temperature=temperature, max_tokens=max_tokens)
