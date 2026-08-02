import asyncio
import uuid

from redis.asyncio import Redis

# Compare-and-delete: a request must never release a lock it no longer
# owns (e.g. its own lock expired and was re-acquired by a new leader).
# Single Redis instance, no cross-node consensus needed, so a hand-rolled
# Lua CAS is enough -- no need for a full Redlock implementation here.
_RELEASE_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


class Coalescer:
    """Collapses concurrent identical (same L1 digest) cache-miss requests
    into a single upstream LLM call. The first request to acquire the lock
    becomes the leader and proceeds normally; followers poll for the
    leader's L1 write and reuse it instead of also calling the LLM.

    Scope is intentionally limited to exact-text duplicates (same digest),
    not semantic neighbors -- there's no stable lock key for "queries
    embedding-near this one," and that's a deliberate simplification, not
    an oversight.
    """

    def __init__(
        self,
        redis: Redis,
        lock_ttl_ms: int,
        poll_interval_ms: int,
        wait_timeout_seconds: float,
    ) -> None:
        self._redis = redis
        self._lock_ttl_ms = lock_ttl_ms
        self._poll_interval_ms = poll_interval_ms
        self._wait_timeout_seconds = wait_timeout_seconds

    async def try_become_leader(self, digest: str) -> str | None:
        token = str(uuid.uuid4())
        acquired = await self._redis.set(
            f"coalesce:{digest}", token, nx=True, px=self._lock_ttl_ms
        )
        return token if acquired else None

    async def release(self, digest: str, token: str) -> None:
        await self._redis.eval(_RELEASE_SCRIPT, 1, f"coalesce:{digest}", token)

    async def wait_for_result(self, l1_key: str) -> str | None:
        """Poll L1 until the leader's write appears, or give up after the
        wait timeout -- the caller is expected to become its own leader on
        timeout, so a stuck leader can't wedge every follower forever."""
        interval = self._poll_interval_ms / 1000
        elapsed = 0.0
        while elapsed < self._wait_timeout_seconds:
            value = await self._redis.get(l1_key)
            if value is not None:
                return value
            await asyncio.sleep(interval)
            elapsed += interval
        return None
