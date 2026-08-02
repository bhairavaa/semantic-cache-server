from redis.asyncio import Redis

from app.core.pricing import estimate_cost_usd
from app.metrics.prometheus_metrics import (
    cache_requests_total,
    estimated_cost_saved_usd_total,
    llm_calls_total,
    lookup_latency_seconds,
)

COUNTS_KEY = "stats:counts"
TOP_QUERIES_KEY = "stats:top_queries"
LATENCY_KEY_PREFIX = "stats:latency:"
COST_SAVED_KEY = "stats:cost_saved_usd"
LATENCY_SAMPLE_CAP = 200
HIT_TYPES = ("exact", "semantic", "none")


class StatsService:
    """Redis-backed counters feeding the built-in dashboard, fanning out to
    Prometheus in the same call so the two observability backends never
    drift apart."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def record_outcome(
        self,
        cache_hit: str,
        latency_ms: float,
        normalized_query: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        source: str = "",
    ) -> None:
        pipe = self._redis.pipeline()
        pipe.hincrby(COUNTS_KEY, cache_hit, 1)
        pipe.zincrby(TOP_QUERIES_KEY, 1, normalized_query)
        latency_key = f"{LATENCY_KEY_PREFIX}{cache_hit}"
        pipe.lpush(latency_key, latency_ms)
        pipe.ltrim(latency_key, 0, LATENCY_SAMPLE_CAP - 1)
        saved = 0.0
        if cache_hit in ("exact", "semantic"):
            saved = estimate_cost_usd(model, input_tokens, output_tokens)
            pipe.incrbyfloat(COST_SAVED_KEY, saved)
        await pipe.execute()

        cache_requests_total.labels(cache_hit_type=cache_hit).inc()
        lookup_latency_seconds.labels(cache_hit_type=cache_hit).observe(latency_ms / 1000)
        if saved:
            estimated_cost_saved_usd_total.inc(saved)
        if source.startswith("llm_"):
            llm_calls_total.inc()

    async def get_summary(self) -> dict:
        counts = await self._redis.hgetall(COUNTS_KEY)
        exact = int(counts.get("exact", 0))
        semantic = int(counts.get("semantic", 0))
        misses = int(counts.get("none", 0))
        total = exact + semantic + misses
        hit_rate = (exact + semantic) / total * 100 if total else 0.0

        avg_hit_latency = await self._avg_latency(["exact", "semantic"])
        avg_miss_latency = await self._avg_latency(["none"])
        cost_saved = float(await self._redis.get(COST_SAVED_KEY) or 0.0)

        return {
            "total_requests": total,
            "exact_hits": exact,
            "semantic_hits": semantic,
            "misses": misses,
            "hit_rate_pct": round(hit_rate, 2),
            "avg_hit_latency_ms": round(avg_hit_latency, 2),
            "avg_miss_latency_ms": round(avg_miss_latency, 2),
            "estimated_cost_saved_usd": round(cost_saved, 6),
        }

    async def get_top_queries(self, limit: int = 10) -> list[dict]:
        results = await self._redis.zrevrange(TOP_QUERIES_KEY, 0, limit - 1, withscores=True)
        return [{"query": query, "count": int(score)} for query, score in results]

    async def get_latency_samples(self) -> dict[str, list[float]]:
        out: dict[str, list[float]] = {}
        for hit_type in HIT_TYPES:
            raw = await self._redis.lrange(f"{LATENCY_KEY_PREFIX}{hit_type}", 0, -1)
            out[hit_type] = [float(v) for v in raw]
        return out

    async def _avg_latency(self, hit_types: list[str]) -> float:
        samples: list[float] = []
        for hit_type in hit_types:
            raw = await self._redis.lrange(f"{LATENCY_KEY_PREFIX}{hit_type}", 0, -1)
            samples.extend(float(v) for v in raw)
        return sum(samples) / len(samples) if samples else 0.0
