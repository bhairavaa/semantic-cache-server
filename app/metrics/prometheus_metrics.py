from prometheus_client import Counter, Histogram

cache_requests_total = Counter(
    "semantic_cache_requests_total",
    "Total cache queries handled, by outcome",
    labelnames=["cache_hit_type"],
)

lookup_latency_seconds = Histogram(
    "semantic_cache_lookup_latency_seconds",
    "Latency of a query, by which layer served it",
    labelnames=["cache_hit_type"],
)

llm_calls_total = Counter(
    "semantic_cache_llm_calls_total",
    "Total upstream LLM calls actually made (cache misses + coalescing leaders)",
)

estimated_cost_saved_usd_total = Counter(
    "semantic_cache_estimated_cost_saved_usd_total",
    "Estimated USD saved by serving cache hits instead of calling the LLM",
)
