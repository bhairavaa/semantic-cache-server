from app.adapters.vector_store.base import VectorStoreAdapter
from app.config import Settings


def get_vector_store_adapter(settings: Settings) -> VectorStoreAdapter:
    if settings.vector_store_provider == "chroma":
        from app.adapters.vector_store.chroma_store import ChromaVectorStore

        return ChromaVectorStore(settings.chroma_persist_dir, settings.chroma_collection)
    if settings.vector_store_provider == "qdrant":
        from app.adapters.vector_store.qdrant_store import QdrantVectorStore

        return QdrantVectorStore(settings.qdrant_url, settings.qdrant_collection)
    if settings.vector_store_provider == "pinecone":
        from app.adapters.vector_store.pinecone_store import PineconeVectorStore

        return PineconeVectorStore(
            settings.pinecone_api_key,
            settings.pinecone_index_name,
            settings.pinecone_cloud,
            settings.pinecone_region,
        )
    if settings.vector_store_provider == "pgvector":
        from app.adapters.vector_store.pgvector_store import PgVectorStore

        return PgVectorStore(settings.pg_dsn, settings.pgvector_table)
    raise ValueError(f"Unknown VECTOR_STORE_PROVIDER={settings.vector_store_provider}")
