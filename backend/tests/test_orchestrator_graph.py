"""Orchestrator routing tests."""

import pytest

from app.core.rag.intent import is_greeting


def test_greeting_fast_path():
    assert is_greeting("hello")
    assert not is_greeting("how many users signed up last month")


@pytest.mark.asyncio
async def test_classify_route_fallback():
    from app.services.chat_orchestrator import classify_route

    route = await classify_route("what is your refund policy?", None, False)
    assert route == "rag"
