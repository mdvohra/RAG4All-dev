from app.config import settings
from app.core.embeddings.base import BaseEmbeddingProvider
from app.core.tenant_config import (
    tenant_embedding_api_key,
    tenant_embedding_model,
    tenant_embedding_provider,
)
from app.core.tenant_keys import require_tenant_embedding_key
from app.models import Tenant


def get_embedding_provider() -> BaseEmbeddingProvider:
    from app.core.embeddings.gemini import GeminiEmbeddingProvider
    from app.core.embeddings.ollama import OllamaEmbeddingProvider
    from app.core.embeddings.openai import OpenAIEmbeddingProvider
    from app.core.embeddings.sentence_transformers import SentenceTransformersProvider

    providers = {
        "ollama": OllamaEmbeddingProvider,
        "openai": OpenAIEmbeddingProvider,
        "gemini": GeminiEmbeddingProvider,
        "sentence-transformers": SentenceTransformersProvider,
    }
    cls = providers.get(settings.embedding_provider)
    if not cls:
        raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")
    return cls()


def get_embedding_provider_for_tenant(tenant: Tenant | None) -> BaseEmbeddingProvider:
    from app.core.embeddings.gemini import GeminiEmbeddingProvider
    from app.core.embeddings.ollama import OllamaEmbeddingProvider
    from app.core.embeddings.openai import OpenAIEmbeddingProvider
    from app.core.embeddings.sentence_transformers import SentenceTransformersProvider

    provider = tenant_embedding_provider(tenant) if tenant else settings.embedding_provider
    model = tenant_embedding_model(tenant) if tenant else settings.embedding_model

    if provider == "ollama":
        return OllamaEmbeddingProvider(model=model)

    require_tenant_embedding_key(tenant)
    api_key = tenant_embedding_api_key(tenant)

    if provider == "openai":
        if not api_key:
            from app.core.tenant_keys import TenantApiKeyRequired

            raise TenantApiKeyRequired()
        return OpenAIEmbeddingProvider(api_key=api_key, model=model)

    if provider == "gemini":
        if not api_key:
            from app.core.tenant_keys import TenantApiKeyRequired

            raise TenantApiKeyRequired()
        return GeminiEmbeddingProvider(api_key=api_key, model=model)

    if provider == "sentence-transformers":
        return SentenceTransformersProvider()

    raise ValueError(f"Unknown embedding provider: {provider}")
