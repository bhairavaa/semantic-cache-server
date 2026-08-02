from openai import AsyncOpenAI

from app.adapters.embeddings.base import EmbeddingProvider

# OpenAI has no "inspect a model's output dimension" endpoint, and the
# vector store must be sized *before* any text is ever embedded (ensure_ready
# runs at startup). So the dimension must be known upfront for whichever
# model is configured -- these are the current standard embedding models.
_KNOWN_DIMENSIONS = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
}


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self, api_key: str | None, model: str) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required when EMBEDDING_PROVIDER=openai")
        if model not in _KNOWN_DIMENSIONS:
            raise ValueError(
                f"Unknown OpenAI embedding model '{model}' -- its output dimension must be "
                "known upfront to size the vector store. Add it to _KNOWN_DIMENSIONS in "
                f"openai_embeddings.py, or use one of: {', '.join(_KNOWN_DIMENSIONS)}"
            )
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._dimension = _KNOWN_DIMENSIONS[model]

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed_text(self, text: str) -> list[float]:
        vectors = await self.embed_batch([text])
        return vectors[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.embeddings.create(input=texts, model=self._model)
        return [item.embedding for item in response.data]
