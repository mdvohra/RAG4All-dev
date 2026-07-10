from app.services.chat_orchestrator import ChatOrchestrator
from app.models import Conversation


async def collect_chat_reply(
    orchestrator: ChatOrchestrator,
    conv: Conversation,
    message: str,
    *,
    collection_slug: str | None = "default",
    collection_id: str | None = None,
    mode: str = "auto",
) -> tuple[str, float]:
    content = ""
    confidence = 0.0
    async for event in orchestrator.chat_stream(
        conv,
        message,
        collection_slug=collection_slug,
        collection_id=collection_id,
        mode=mode,
    ):
        if event["type"] == "token":
            content += event["content"]
        elif event["type"] == "fallback":
            content = event["content"]
        elif event["type"] == "confidence":
            confidence = event["confidence"]
        elif event["type"] == "done":
            break
    return content.strip(), confidence


def truncate_for_channel(text: str, channel: str, max_chars: int) -> str:
    limit = max_chars
    if channel == "instagram":
        limit = min(limit, 1000)
    elif channel == "messenger":
        limit = min(limit, 2000)
    if len(text.encode("utf-8")) <= limit:
        return text
    trimmed = text
    while trimmed and len(trimmed.encode("utf-8")) > limit:
        trimmed = trimmed[:-1]
    return trimmed + "…" if trimmed else text[:limit]


def should_handoff(text: str, keywords: list[str]) -> bool:
    lower = text.lower()
    return any(kw.lower() in lower for kw in keywords) or "[HANDOFF]" in text
