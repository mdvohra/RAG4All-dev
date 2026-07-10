from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.text2sql_graph import get_text2sql_graph
from app.config import settings
from app.core.conversation import save_message
from app.models import ConnectionStatus, Conversation, DataSource, Tenant
from app.services.data_source_service import get_tenant_data_source
from app.services.chat_trace import trace_chat_step, trace_event_from_payload
from app.services.schema_sync import get_latest_schema_context


class Text2SQLService:
    def __init__(self, db: AsyncSession, tenant: Tenant | None = None):
        self.db = db
        self.tenant = tenant

    async def _get_ready_data_source(self) -> DataSource | None:
        if not self.tenant:
            return None
        ds = await get_tenant_data_source(self.db, self.tenant.id)
        if not ds or ds.connection_status != ConnectionStatus.connected:
            return ds if ds and ds.last_synced_at else None
        return ds

    async def chat_stream(
        self,
        conversation: Conversation,
        message: str,
        ds: DataSource,
        collection_slug: str | None = None,
    ) -> AsyncIterator[dict]:
        schema_context = await get_latest_schema_context(self.db, ds)
        if not schema_context:
            yield {"type": "token", "content": "Database schema is not synced yet. Please sync your database first."}
            yield {"type": "done", "sources": []}
            return

        await save_message(self.db, conversation.id, "user", message)
        yield {"type": "route", "route": "text2sql"}

        graph = get_text2sql_graph(self.tenant, ds)
        initial_state = {
            "question": message,
            "schema_context": schema_context,
            "dialect": ds.db_type.value if hasattr(ds.db_type, "value") else str(ds.db_type),
            "attempts": 0,
            "max_retries": settings.text2sql_max_retries,
            "conversation_id": str(conversation.id),
        }

        final_state: dict[str, Any] = {}
        async for event in graph.astream(initial_state):
            for node_name, node_output in event.items():
                if isinstance(node_output, dict):
                    final_state.update(node_output)
                    if node_output.get("generated_sql") and settings.text2sql_show_sql_to_user:
                        yield {"type": "sql", "sql": node_output["generated_sql"], "attempt": final_state.get("attempts", 1)}
                    if node_output.get("last_error") or node_output.get("validation_error") or node_output.get("execution_error"):
                        err = node_output.get("last_error") or node_output.get("validation_error") or node_output.get("execution_error")
                        yield {"type": "retry", "attempt": final_state.get("attempts", 0), "error": err}
                    if node_output.get("rows") is not None:
                        yield {
                            "type": "table_result",
                            "rows": node_output["rows"][:10],
                            "row_count": len(node_output["rows"]),
                        }

        answer = final_state.get("answer", "No answer generated.")
        if settings.text2sql_show_sql_to_user and final_state.get("generated_sql"):
            yield {"type": "sql", "sql": final_state["generated_sql"], "final": True}

        final_trace = await trace_chat_step(
            self.db,
            conversation.id,
            "text2sql.complete",
            question=message,
            route="text2sql",
            answer=answer,
            sql=final_state.get("generated_sql"),
            extra={
                "attempts": final_state.get("attempts"),
                "row_count": len(final_state.get("rows") or []),
            },
        )
        if final_trace:
            yield trace_event_from_payload(final_trace)

        yield {"type": "confidence", "confidence": 1.0}
        yield {"type": "token", "content": answer}
        await save_message(
            self.db,
            conversation.id,
            "assistant",
            answer,
            sources=[],
            confidence_score=1.0,
            retrieval_metadata={
                "route": "text2sql",
                "sql": final_state.get("generated_sql"),
                "attempts": final_state.get("attempts"),
                "row_count": len(final_state.get("rows") or []),
            },
        )
        yield {"type": "done", "sources": []}
