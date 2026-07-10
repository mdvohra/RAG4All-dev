"""Tests for LLM adapter."""

from app.agents.llm_adapter import get_langchain_chat_model


def test_get_langchain_chat_model_ollama():
    model = get_langchain_chat_model(None)
    assert model is not None
    assert hasattr(model, "ainvoke") or hasattr(model, "_generate")
