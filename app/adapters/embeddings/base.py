from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimension this provider produces. Vector-store adapters use
        this to create/validate their collection/index/table, and switching
        providers without reindexing must be caught, not silently corrupt
        search results."""
        ...

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]: ...

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...
