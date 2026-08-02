from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict:
    """Liveness probe: process is up. Does not check downstream dependencies."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> dict:
    """Readiness probe: verifies Redis and the active vector store are reachable."""
    try:
        redis_ok = bool(await request.app.state.redis.ping())
    except Exception:
        redis_ok = False
    vector_store_ok = await request.app.state.vector_store.health_check()
    ready = redis_ok and vector_store_ok
    return {
        "status": "ok" if ready else "degraded",
        "redis": redis_ok,
        "vector_store": vector_store_ok,
    }
