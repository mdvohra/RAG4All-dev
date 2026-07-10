"""Structured chat tracing for local debugging and audit."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import AuditLog

logger = logging.getLogger("chat.trace")


def _truncate(text: str | None, limit: int = 4000) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [{len(text) - limit} chars truncated]"


def format_langchain_prompt(prompt: ChatPromptTemplate, variables: dict[str, Any]) -> str:
    """Render a LangChain prompt template into readable combined text."""
    try:
        messages = prompt.format_messages(**variables)
    except Exception as e:
        return f"[prompt format error: {e}]"
    parts: list[str] = []
    for msg in messages:
        role = getattr(msg, "type", None) or getattr(msg, "role", "message")
        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        parts.append(f"[{role.upper()}]\n{content}")
    return "\n\n".join(parts)


def _log_block(step: str, payload: dict[str, Any]) -> None:
    lines = [
        "",
        "=" * 72,
        f"CHAT TRACE · {step}",
        "=" * 72,
    ]
    for key, value in payload.items():
        if value is None or value == "":
            continue
        if isinstance(value, (dict, list)):
            text = json.dumps(value, indent=2, default=str)
        else:
            text = str(value)
        lines.append(f"\n--- {key} ---\n{_truncate(text)}")
    lines.append("=" * 72)
    logger.info("\n".join(lines))


async def trace_chat_step(
    db: AsyncSession | None,
    conversation_id: uuid.UUID | None,
    step: str,
    *,
    question: str | None = None,
    route: str | None = None,
    prompt_name: str | None = None,
    system_prompt: str | None = None,
    user_prompt: str | None = None,
    combined_prompt: str | None = None,
    llm_response: str | None = None,
    answer: str | None = None,
    sql: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not settings.chat_trace_enabled:
        return {}

    payload: dict[str, Any] = {
        "step": step,
        "question": question,
        "route": route,
        "prompt_name": prompt_name,
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "combined_prompt": combined_prompt,
        "llm_response": llm_response,
        "answer": answer,
        "sql": sql,
    }
    if extra:
        payload["extra"] = extra

    _log_block(step, payload)

    if db is not None and conversation_id is not None and settings.audit_log_enabled:
        db.add(
            AuditLog(
                conversation_id=conversation_id,
                event_type="chat.trace",
                payload={k: v for k, v in payload.items() if v is not None},
            )
        )
        await db.flush()

    return payload


def trace_event_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """SSE debug event for optional client-side inspection."""
    return {"type": "debug", "trace": payload}
