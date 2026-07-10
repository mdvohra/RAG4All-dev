import google.generativeai as genai

from app.config import settings
from app.core.embeddings.base import BaseEmbeddingProvider


class GeminiEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = api_key or settings.google_api_key
        self._model = model or settings.embedding_model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self._api_key:
            raise ValueError("Gemini API key is required for embeddings")
        genai.configure(api_key=self._api_key)
        vectors = []
        for text in texts:
            result = genai.embed_content(model=f"models/{self._model}", content=text)
            vectors.append(result["embedding"])
        return vectors
