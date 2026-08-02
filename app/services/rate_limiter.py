import time

from fastapi import HTTPException
from redis.asyncio import Redis


class RateLimiter:
    """Fixed-window counter per client key. Simple and transparent rather
    than the most precise algorithm (sliding window / token bucket) --
    slowapi/fastapi-limiter are the production alternative worth reaching
    for if you need smoother limiting than a fixed window gives you."""

    def __init__(self, redis: Redis, requests_per_minute: int) -> None:
        self._redis = redis
        self._limit = requests_per_minute

    async def check(self, client_key: str) -> None:
        window = int(time.time() // 60)
        key = f"ratelimit:{client_key}:{window}"
        count = await self._redis.incr(key)
        if count == 1:
            await self._redis.expire(key, 60)
        if count > self._limit:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded",
                headers={"Retry-After": "60"},
            )
