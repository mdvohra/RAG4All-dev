import httpx

from app.config import settings
from app.core.embeddings.base import BaseEmbeddingProvider


class OllamaEmbeddingProvider(BaseEmbeddingProvider):
    def __init__(self, model: str | None = None, base_url: str | None = None) -> None:
        self._model = model or settings.embedding_model
        self._base_url = (base_url or settings.ollama_base_url).rstrip("/")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=120.0) as client:
            vectors = []
            for text in texts:
                resp = await client.post(
                    f"{self._base_url}/api/embeddings",
                    json={"model": self._model, "prompt": text},
                )
                resp.raise_for_status()
                vectors.append(resp.json()["embedding"])
            return vectors
