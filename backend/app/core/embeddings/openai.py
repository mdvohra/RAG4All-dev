from openai import AsyncOpenAI

from app.config import settings
from app.core.embeddings.base import BaseEmbeddingProvider


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = api_key or settings.openai_api_key or settings.llm_api_key
        self._model = model or settings.embedding_model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self._api_key:
            raise ValueError("OpenAI API key is required for embeddings")
        client = AsyncOpenAI(api_key=self._api_key)
        resp = await client.embeddings.create(
            model=self._model,
            input=texts,
            dimensions=settings.embedding_dimension,
        )
        return [d.embedding for d in resp.data]
