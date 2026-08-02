from fastapi import APIRouter, Depends

from app.deps import get_stats_service, get_ttl_pruner
from app.services.stats_service import StatsService
from app.services.ttl_pruner import TtlPruner

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/summary")
async def summary(
    stats: StatsService = Depends(get_stats_service),
    pruner: TtlPruner = Depends(get_ttl_pruner),
) -> dict:
    result = await stats.get_summary()
    result["pruner"] = {"last_run_at": pruner.last_run_at, "pruned_count": pruner.pruned_count}
    return result


@router.get("/top-queries")
async def top_queries(
    limit: int = 10, stats: StatsService = Depends(get_stats_service)
) -> list[dict]:
    return await stats.get_top_queries(limit)


@router.get("/latency-comparison")
async def latency_comparison(stats: StatsService = Depends(get_stats_service)) -> dict:
    return await stats.get_latency_samples()
