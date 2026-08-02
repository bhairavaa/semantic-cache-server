from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

router = APIRouter(tags=["admin"])


@router.get("/")
async def root() -> RedirectResponse:
    return RedirectResponse(url="/dashboard")


@router.get("/dashboard")
async def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "dashboard.html")


@router.post("/api/admin/flush")
async def flush_cache(request: Request) -> dict:
    """Demo reset button: clears L1 (Redis exact-match + validity keys) and
    the dashboard stats counters. Does not delete L2 vector store entries --
    there's no adapter-agnostic "delete all", and a real admin endpoint like
    this would need auth in front of it; both are out of scope for a demo
    reset. A subsequent semantic search can still match pre-flush entries,
    which is an acceptable trade-off for what this button is for."""
    redis = request.app.state.redis
    deleted = 0
    async for key in redis.scan_iter(match="cache:*"):
        await redis.delete(key)
        deleted += 1
    async for key in redis.scan_iter(match="stats:*"):
        await redis.delete(key)
        deleted += 1
    return {"status": "ok", "keys_deleted": deleted}
