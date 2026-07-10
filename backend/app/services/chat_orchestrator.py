from collections.abc import AsyncIterator
from typing import Any, Literal
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_adapter import get_langchain_chat_model
from app.agents.prompts import ROUTE_PROMPT
from app.config import settings
from app.core.rag.intent import is_document_overview_question, is_greeting, is_support_question
from app.models import ConnectionStatus, Conversation, Tenant
from app.services.chat_trace import format_langchain_prompt, trace_chat_step, trace_event_from_payload
from app.core.tenant_keys import TenantApiKeyRequired, require_tenant_llm_key
from app.services.data_source_service import get_tenant_data_source
from app.services.rag_service import RAGService
from app.services.schema_sync import get_latest_schema_context
from app.services.text2sql_service import Text2SQLService


async def classify_route(
    message: str,
    tenant: Tenant | None,
    has_data_source: bool,
    db: AsyncSession | None = None,
    conversation_id: uuid.UUID | None = None,
) -> Literal["general", "rag", "text2sql"]:
    if not has_data_source or not settings.text2sql_enabled:
        return "rag"
    if settings.orchestrator_mode == "rules":
        return "rag"
    try:
        llm = get_langchain_chat_model(tenant)
        chain = ROUTE_PROMPT | llm
        variables = {"message": message}
        combined = format_langchain_prompt(ROUTE_PROMPT, variables)
        resp = await chain.ainvoke(variables)
        text = (resp.content if hasattr(resp, "content") else str(resp)).strip().lower()
        route: Literal["general", "rag", "text2sql"] = "rag"
        if "text2sql" in text or "sql" in text:
            route = "text2sql"
        elif "general" in text:
            route = "general"
        await trace_chat_step(
            db,
            conversation_id,
            "orchestrator.route",
            question=message,
            route=route,
            prompt_name="ROUTE_PROMPT",
            combined_prompt=combined,
            llm_response=text,
        )
        return route
    except Exception as e:
        await trace_chat_step(
            db,
            conversation_id,
            "orchestrator.route.error",
            question=message,
            route="rag",
            extra={"error": str(e)},
        )
        return "rag"


class ChatOrchestrator:
    def __init__(self, db: AsyncSession, tenant: Tenant | None = None):
        self.db = db
        self.tenant = tenant
        self.rag = RAGService(db, tenant)
        self.text2sql = Text2SQLService(db, tenant)

    async def _has_synced_data_source(self) -> bool:
        if not self.tenant:
            return False
        ds = await get_tenant_data_source(self.db, self.tenant.id)
        return bool(ds and ds.last_synced_at and ds.connection_status == ConnectionStatus.connected)

    async def chat_stream(
        self,
        conversation: Conversation,
        message: str,
        collection_slug: str | None = None,
        collection_id: str | None = None,
        filters: dict[str, Any] | None = None,
        mode: str = "auto",
    ) -> AsyncIterator[dict]:
        try:
            require_tenant_llm_key(self.tenant)
        except TenantApiKeyRequired as e:
            msg = str(e)
            yield {"type": "fallback", "content": msg}
            yield {"type": "done", "sources": []}
            return

        start_trace = await trace_chat_step(
            self.db,
            conversation.id,
            "chat.start",
            question=message,
            extra={"mode": mode, "collection_slug": collection_slug},
        )
        if start_trace:
            yield trace_event_from_payload(start_trace)

        if not settings.text2sql_enabled:
            async for event in self.rag.chat_stream(
                conversation, message, collection_slug=collection_slug, collection_id=collection_id, filters=filters
            ):
                yield event
            return

        has_ds = await self._has_synced_data_source()

        route: Literal["general", "rag", "text2sql"] = "rag"
        if mode in ("general", "rag", "text2sql"):
            route = mode  # type: ignore
        elif has_ds:
            if is_greeting(message) or is_support_question(message) or is_document_overview_question(message):
                route = "rag"
            else:
                route = await classify_route(message, self.tenant, has_ds, self.db, conversation.id)

        route_trace = await trace_chat_step(
            self.db,
            conversation.id,
            "chat.route",
            question=message,
            route=route,
            extra={"has_data_source": has_ds, "mode": mode},
        )
        if route_trace:
            yield trace_event_from_payload(route_trace)

        yield {"type": "route", "route": route}

        if route == "text2sql" and has_ds:
            ds = await get_tenant_data_source(self.db, self.tenant.id)  # type: ignore
            async for event in self.text2sql.chat_stream(conversation, message, ds, collection_slug):
                if event.get("type") != "route":
                    yield event
            return

        async for event in self.rag.chat_stream(
            conversation, message, collection_slug=collection_slug, collection_id=collection_id, filters=filters
        ):
            yield event
