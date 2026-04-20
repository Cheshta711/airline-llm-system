# shared/utils/redis_client.py
import redis.asyncio as aioredis
import json
import os
from typing import Any, Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

# Singleton async Redis client
_redis_client: Optional[aioredis.Redis] = None


async def get_redis_client() -> aioredis.Redis:
    """Return a shared async Redis client (singleton pattern)."""
    global _redis_client
    if _redis_client is None:
        _redis_client = await aioredis.from_url(
            REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def cache_get(key: str) -> Optional[Any]:
    """Fetch a JSON-serialised value from Redis."""
    client = await get_redis_client()
    raw = await client.get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def cache_set(key: str, value: Any, ttl_seconds: int = 300) -> None:
    """Store a JSON-serialised value in Redis with an optional TTL."""
    client = await get_redis_client()
    await client.setex(key, ttl_seconds, json.dumps(value, default=str))


async def cache_delete(key: str) -> None:
    """Remove a key from Redis."""
    client = await get_redis_client()
    await client.delete(key)


async def rate_limit_check(key: str, limit: int = 60, window: int = 60) -> bool:
    """
    Sliding-window rate limiter.
    Returns True when the request is allowed, False when throttled.
    """
    client = await get_redis_client()
    current = await client.incr(key)
    if current == 1:
        await client.expire(key, window)
    return current <= limit
