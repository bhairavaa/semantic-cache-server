from datetime import datetime

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, PointStruct, Range, VectorParams

from app.adapters.vector_store.base import VectorMatch, VectorStoreAdapter


class QdrantVectorStore(VectorStoreAdapter):
    def __init__(self, url: str, collection_name: str) -> None:
        self._client = AsyncQdrantClient(url=url)
        self._collection_name = collection_name

    async def ensure_ready(self, dimension: int) -> None:
        exists = await self._client.collection_exists(self._collection_name)
        if not exists:
            await self._client.create_collection(
                collection_name=self._collection_name,
                vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
            )
            return

        info = await self._client.get_collection(self._collection_name)
        existing_dim = info.config.params.vectors.size
        if existing_dim != dimension:
            raise ValueError(
                f"Qdrant collection '{self._collection_name}' was built with dimension "
                f"{existing_dim}, but the active embedding provider produces {dimension}. "
                "Use a different QDRANT_COLLECTION name or reindex."
            )

    async def upsert(self, id: str, embedding: list[float], metadata: dict) -> None:
        await self._client.upsert(
            collection_name=self._collection_name,
            points=[PointStruct(id=id, vector=embedding, payload=metadata)],
        )

    async def query(self, embedding: list[float], top_k: int = 3) -> list[VectorMatch]:
        result = await self._client.query_points(
            collection_name=self._collection_name,
            query=embedding,
            limit=top_k,
            with_payload=True,
        )
        return [
            VectorMatch(id=str(point.id), score=point.score, metadata=point.payload or {})
            for point in result.points
        ]

    async def delete_batch(self, ids: list[str]) -> None:
        if not ids:
            return
        await self._client.delete(collection_name=self._collection_name, points_selector=ids)

    async def delete_older_than(self, cutoff: datetime) -> int:
        condition = Filter(
            must=[FieldCondition(key="created_at", range=Range(lt=cutoff.timestamp()))]
        )
        count_result = await self._client.count(
            collection_name=self._collection_name, count_filter=condition
        )
        if count_result.count:
            await self._client.delete(
                collection_name=self._collection_name, points_selector=condition
            )
        return count_result.count

    async def health_check(self) -> bool:
        try:
            await self._client.get_collections()
            return True
        except Exception:
            return False
