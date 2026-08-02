from fastapi import APIRouter, Depends

from app.core.models import QueryRequest, QueryResponse
from app.deps import enforce_rate_limit, get_cache_orchestrator
from app.services.cache_orchestrator import CacheOrchestrator

router = APIRouter(tags=["query"])


@router.post("/api/query", response_model=QueryResponse, dependencies=[Depends(enforce_rate_limit)])
async def query(
    body: QueryRequest,
    orchestrator: CacheOrchestrator = Depends(get_cache_orchestrator),
) -> QueryResponse:
    return await orchestrator.handle_query(body.query)
