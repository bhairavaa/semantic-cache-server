import json
import time
import uuid

from redis.asyncio import Redis

from app.adapters.embeddings.base import EmbeddingProvider
from app.adapters.llm.base import LLMProvider
from app.adapters.vector_store.base import VectorStoreAdapter
from app.core.logging_config import get_logger
from app.core.models import QueryResponse
from app.core.normalization import digest, normalize
from app.core.pricing import estimate_cost_usd
from app.core.resilience import call_embedding_resilient, call_llm_resilient
from app.services.coalescer import Coalescer
from app.services.stats_service import StatsService

logger = get_logger(__name__)

L1_KEY_PREFIX = "cache:exact:"
VALID_KEY_PREFIX = "cache:valid:"
STALE_CANDIDATES_KEY = "cache:stale_candidates"


class CacheOrchestrator:
    """The request lifecycle: L1 Redis exact match -> L2 vector semantic
    match -> request coalescing -> LLM on a full miss, with write-back to
    both cache layers and a single stats-recording call site so every
    branch reports consistently.

    L2 staleness: Redis's `cache:valid:{id}` key (not the vector DB) is the
    source of truth for whether an L2 entry is still fresh. A semantic
    match past its validity window is not served -- it's queued for the
    background TtlPruner and treated as a full miss instead.
    """

    def __init__(
        self,
        redis: Redis,
        vector_store: VectorStoreAdapter,
        embedder: EmbeddingProvider,
        llm: LLMProvider,
        stats: StatsService,
        coalescer: Coalescer,
        similarity_threshold: float,
        l1_ttl_seconds: int,
        l2_stale_after_seconds: int,
    ) -> None:
        self._redis = redis
        self._vector_store = vector_store
        self._embedder = embedder
        self._llm = llm
        self._stats = stats
        self._coalescer = coalescer
        self._similarity_threshold = similarity_threshold
        self._l1_ttl_seconds = l1_ttl_seconds
        self._l2_stale_after_seconds = l2_stale_after_seconds

    async def handle_query(self, query: str) -> QueryResponse:
        start = time.perf_counter()
        normalized = normalize(query)
        query_digest = digest(normalized)
        l1_key = f"{L1_KEY_PREFIX}{query_digest}"

        cached_raw = await self._redis.get(l1_key)
        if cached_raw is not None:
            payload = json.loads(cached_raw)
            return await self._respond(
                payload["answer"], "exact", None, start, "l1_redis", normalized, payload
            )

        embedding = await call_embedding_resilient(self._embedder.embed_text, query)
        matches = await self._vector_store.query(embedding, top_k=1)
        if matches and matches[0].score >= self._similarity_threshold:
            best = matches[0]
            if await self._redis.exists(f"{VALID_KEY_PREFIX}{best.id}"):
                payload = {
                    "answer": best.metadata.get("answer", ""),
                    "model": best.metadata.get("model", "unknown"),
                    "input_tokens": best.metadata.get("input_tokens", 0),
                    "output_tokens": best.metadata.get("output_tokens", 0),
                }
                await self._redis.set(l1_key, json.dumps(payload), ex=self._l1_ttl_seconds)
                return await self._respond(
                    payload["answer"],
                    "semantic",
                    best.score,
                    start,
                    "l2_vector_store",
                    normalized,
                    payload,
                )
            # Stale: matched, but past its validity window. Don't serve it --
            # queue for the background pruner and fall through to a full miss.
            await self._redis.sadd(STALE_CANDIDATES_KEY, best.id)

        return await self._handle_miss(query, normalized, l1_key, query_digest, embedding, start)

    async def _handle_miss(
        self,
        query: str,
        normalized: str,
        l1_key: str,
        query_digest: str,
        embedding: list[float],
        start: float,
    ) -> QueryResponse:
        token = await self._coalescer.try_become_leader(query_digest)
        if token is None:
            coalesced_raw = await self._coalescer.wait_for_result(l1_key)
            if coalesced_raw is not None:
                payload = json.loads(coalesced_raw)
                return await self._respond(
                    payload["answer"], "none", None, start, "coalesced", normalized, payload
                )
            # Safety valve: the leader never finished in time. Proceed as
            # our own leader rather than waiting forever.
            token = await self._coalescer.try_become_leader(query_digest)

        try:
            llm_response = await call_llm_resilient(self._llm.generate, query)
            payload = {
                "answer": llm_response.text,
                "model": llm_response.model,
                "input_tokens": llm_response.input_tokens or 0,
                "output_tokens": llm_response.output_tokens or 0,
            }
            entry_id = str(uuid.uuid4())

            await self._redis.set(l1_key, json.dumps(payload), ex=self._l1_ttl_seconds)
            await self._vector_store.upsert(
                id=entry_id,
                embedding=embedding,
                metadata={**payload, "normalized_query": normalized, "created_at": time.time()},
            )
            await self._redis.set(
                f"{VALID_KEY_PREFIX}{entry_id}", "1", ex=self._l2_stale_after_seconds
            )
            return await self._respond(
                payload["answer"],
                "none",
                None,
                start,
                f"llm_{llm_response.model}",
                normalized,
                payload,
            )
        finally:
            if token is not None:
                await self._coalescer.release(query_digest, token)

    async def _respond(
        self,
        answer: str,
        cache_hit: str,
        similarity_score: float | None,
        start: float,
        source: str,
        normalized_query: str,
        payload: dict,
    ) -> QueryResponse:
        latency_ms = (time.perf_counter() - start) * 1000
        cost_saved_usd = 0.0
        if cache_hit in ("exact", "semantic"):
            cost_saved_usd = estimate_cost_usd(
                payload.get("model", "unknown"),
                payload.get("input_tokens", 0),
                payload.get("output_tokens", 0),
            )
        logger.info(
            "query_handled",
            cache_hit=cache_hit,
            similarity_score=similarity_score,
            latency_ms=round(latency_ms, 2),
            source=source,
            cost_saved_usd=cost_saved_usd,
        )
        await self._stats.record_outcome(
            cache_hit=cache_hit,
            latency_ms=latency_ms,
            normalized_query=normalized_query,
            model=payload.get("model", "unknown"),
            input_tokens=payload.get("input_tokens", 0),
            output_tokens=payload.get("output_tokens", 0),
            source=source,
        )
        return QueryResponse(
            answer=answer,
            cache_hit=cache_hit,
            similarity_score=similarity_score,
            latency_ms=latency_ms,
            source=source,
            cost_saved_usd=cost_saved_usd,
        )
