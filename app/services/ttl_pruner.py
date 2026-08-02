import asyncio
import contextlib
import time
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis

from app.adapters.vector_store.base import VectorStoreAdapter
from app.core.logging_config import get_logger

logger = get_logger(__name__)

STALE_CANDIDATES_KEY = "cache:stale_candidates"


class TtlPruner:
    """Background sweeper for L2 entries. Redis's `cache:valid:{id}` keys
    are the real source of truth for staleness (see CacheOrchestrator) --
    this task just catches up the vector store to match: it drains ids that
    were lazily flagged stale on read, plus a periodic safety-net sweep for
    entries that were written but never re-queried, so never got flagged."""

    def __init__(
        self,
        redis: Redis,
        vector_store: VectorStoreAdapter,
        interval_seconds: float,
        stale_after_seconds: int,
        batch_size: int = 100,
    ) -> None:
        self._redis = redis
        self._vector_store = vector_store
        self._interval_seconds = interval_seconds
        self._stale_after_seconds = stale_after_seconds
        self._batch_size = batch_size
        self.last_run_at: float | None = None
        self.pruned_count = 0
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run_forever())

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task

    async def _run_forever(self) -> None:
        while True:
            try:
                await self.run_once()
            except Exception:
                logger.exception("ttl_pruner_error")
            await asyncio.sleep(self._interval_seconds)

    async def run_once(self) -> int:
        pruned_this_run = 0

        stale_ids = await self._redis.spop(STALE_CANDIDATES_KEY, self._batch_size)
        if stale_ids:
            await self._vector_store.delete_batch(list(stale_ids))
            pruned_this_run += len(stale_ids)

        cutoff = datetime.now(UTC) - timedelta(seconds=self._stale_after_seconds)
        pruned_this_run += await self._vector_store.delete_older_than(cutoff)

        self.last_run_at = time.time()
        self.pruned_count += pruned_this_run
        if pruned_this_run:
            logger.info("ttl_pruner_run", pruned=pruned_this_run)
        return pruned_this_run
