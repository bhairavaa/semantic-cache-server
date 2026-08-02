from app.adapters.embeddings.base import EmbeddingProvider
from app.config import Settings


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "local":
        from app.adapters.embeddings.local_embeddings import LocalEmbeddingProvider

        return LocalEmbeddingProvider(settings.local_embedding_model)
    if settings.embedding_provider == "openai":
        from app.adapters.embeddings.openai_embeddings import OpenAIEmbeddingProvider

        return OpenAIEmbeddingProvider(settings.openai_api_key, settings.openai_embedding_model)
    raise ValueError(f"Unknown EMBEDDING_PROVIDER={settings.embedding_provider}")
