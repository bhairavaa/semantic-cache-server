from fastapi import Request

from app.services.cache_orchestrator import CacheOrchestrator
from app.services.rate_limiter import RateLimiter
from app.services.stats_service import StatsService
from app.services.ttl_pruner import TtlPruner


def get_cache_orchestrator(request: Request) -> CacheOrchestrator:
    return request.app.state.cache_orchestrator


def get_stats_service(request: Request) -> StatsService:
    return request.app.state.stats_service


def get_ttl_pruner(request: Request) -> TtlPruner:
    return request.app.state.ttl_pruner


async def enforce_rate_limit(request: Request) -> None:
    limiter: RateLimiter = request.app.state.rate_limiter
    client_key = request.client.host if request.client else "unknown"
    await limiter.check(client_key)
