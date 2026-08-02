import asyncio
from datetime import datetime

import chromadb

from app.adapters.vector_store.base import VectorMatch, VectorStoreAdapter


class ChromaVectorStore(VectorStoreAdapter):
    """Local, embedded vector store — zero external infra. Chroma's client is
    synchronous, so every call is offloaded via asyncio.to_thread to avoid
    blocking the event loop."""

    def __init__(self, persist_dir: str, collection_name: str) -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._collection_name = collection_name
        self._collection = None

    async def ensure_ready(self, dimension: int) -> None:
        def _ensure():
            return self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )

        self._collection = await asyncio.to_thread(_ensure)

    async def upsert(self, id: str, embedding: list[float], metadata: dict) -> None:
        await asyncio.to_thread(
            self._collection.upsert,
            ids=[id],
            embeddings=[embedding],
            metadatas=[metadata],
        )

    async def query(self, embedding: list[float], top_k: int = 3) -> list[VectorMatch]:
        if await asyncio.to_thread(self._collection.count) == 0:
            return []

        result = await asyncio.to_thread(
            self._collection.query,
            query_embeddings=[embedding],
            n_results=top_k,
            include=["metadatas", "distances"],
        )
        matches: list[VectorMatch] = []
        ids = result.get("ids", [[]])[0]
        distances = result.get("distances", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        for id_, distance, metadata in zip(ids, distances, metadatas):
            similarity = 1.0 - distance
            matches.append(VectorMatch(id=id_, score=similarity, metadata=metadata or {}))
        return matches

    async def delete_batch(self, ids: list[str]) -> None:
        if not ids:
            return
        await asyncio.to_thread(self._collection.delete, ids=ids)

    async def delete_older_than(self, cutoff: datetime) -> int:
        cutoff_ts = cutoff.timestamp()

        def _delete() -> int:
            stale = self._collection.get(where={"created_at": {"$lt": cutoff_ts}})
            stale_ids = stale.get("ids", [])
            if stale_ids:
                self._collection.delete(ids=stale_ids)
            return len(stale_ids)

        return await asyncio.to_thread(_delete)

    async def health_check(self) -> bool:
        try:
            await asyncio.to_thread(self._client.heartbeat)
            return True
        except Exception:
            return False
