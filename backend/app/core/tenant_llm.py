"""LLM provider built from tenant-specific credentials."""

from collections.abc import AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agents.llm_adapter import get_langchain_chat_model
from app.config import settings
from app.core.llm.base import BaseLLMProvider, LLMMessage
from app.core.llm.factory import get_llm_provider
from app.core.tenant_config import tenant_has_llm_api_key
from app.core.tenant_keys import require_tenant_llm_key, uses_tenant_only_keys
from app.models import Tenant


def _to_langchain_messages(system: str, messages: list[LLMMessage]):
    out = [SystemMessage(content=system)]
    for m in messages:
        if m.role == "assistant":
            out.append(AIMessage(content=m.content))
        else:
            out.append(HumanMessage(content=m.content))
    return out


class TenantAwareLLMProvider(BaseLLMProvider):
    def __init__(self, tenant: Tenant | None, collection_slug: str | None = None) -> None:
        self.tenant = tenant
        self.collection_slug = collection_slug

    def _use_global_fallback(self) -> bool:
        if not self.tenant:
            return True
        if uses_tenant_only_keys():
            return False
        return not tenant_has_llm_api_key(self.tenant)

    async def complete(self, system: str, messages: list[LLMMessage]) -> str:
        if self._use_global_fallback():
            llm = get_llm_provider(self.collection_slug)
            return await llm.complete(system, messages)

        require_tenant_llm_key(self.tenant)
        llm = get_langchain_chat_model(self.tenant, self.collection_slug)
        resp = await llm.ainvoke(_to_langchain_messages(system, messages))
        return resp.content if hasattr(resp, "content") else str(resp)

    async def stream(self, system: str, messages: list[LLMMessage]) -> AsyncIterator[str]:
        if self._use_global_fallback():
            llm = get_llm_provider(self.collection_slug)
            async for token in llm.stream(system, messages):
                yield token
            return

        require_tenant_llm_key(self.tenant)
        llm = get_langchain_chat_model(self.tenant, self.collection_slug)
        async for chunk in llm.astream(_to_langchain_messages(system, messages)):
            if chunk.content:
                yield chunk.content if isinstance(chunk.content, str) else str(chunk.content)


def get_llm_for_tenant(tenant: Tenant | None, collection_slug: str | None = None) -> BaseLLMProvider:
    return TenantAwareLLMProvider(tenant, collection_slug)
