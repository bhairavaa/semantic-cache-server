from typing import Literal

from pydantic import BaseModel, Field

CacheHitType = Literal["exact", "semantic", "none"]


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)


class QueryResponse(BaseModel):
    answer: str
    cache_hit: CacheHitType
    similarity_score: float | None = None
    latency_ms: float
    source: str
    cost_saved_usd: float = 0.0
