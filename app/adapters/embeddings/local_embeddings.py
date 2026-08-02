import asyncio

from sentence_transformers import SentenceTransformer

from app.adapters.embeddings.base import EmbeddingProvider


class LocalEmbeddingProvider(EmbeddingProvider):
    """Runs a sentence-transformers model locally — no API key, no network
    call per request, zero marginal cost. Model load happens once at startup."""

    def __init__(self, model_name: str) -> None:
        self._model = SentenceTransformer(model_name)
        self._dimension = self._model.get_embedding_dimension()

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed_text(self, text: str) -> list[float]:
        vectors = await self.embed_batch([text])
        return vectors[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        # Sync/CPU-bound model call — offload so it doesn't block the event loop.
        embeddings = await asyncio.to_thread(
            self._model.encode, texts, normalize_embeddings=True
        )
        return embeddings.tolist()
