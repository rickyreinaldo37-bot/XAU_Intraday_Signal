"""Async cache with Redis backend and transparent in-memory fallback.

If CACHE_URL is unset or Redis is unreachable, the app keeps working with a
per-process TTL cache so local development needs zero infrastructure.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


class Cache:
    def __init__(self, url: str = "") -> None:
        self._url = url
        self._redis = None
        self._mem: dict[str, tuple[float, str]] = {}

    async def connect(self) -> None:
        if not self._url:
            logger.info("CACHE_URL not set - using in-memory cache")
            return
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self._url, decode_responses=True)
            await client.ping()
            self._redis = client
            logger.info("Connected to Redis cache at %s", self._url)
        except Exception as exc:  # pragma: no cover - depends on environment
            logger.warning("Redis unavailable (%s) - falling back to in-memory cache", exc)
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()

    async def get_json(self, key: str) -> Any | None:
        raw = await self._get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        await self._set(key, json.dumps(value), ttl_seconds)

    async def _get(self, key: str) -> str | None:
        if self._redis is not None:
            try:
                return await self._redis.get(key)
            except Exception:  # pragma: no cover
                pass
        entry = self._mem.get(key)
        if entry is None:
            return None
        expires_at, raw = entry
        if time.monotonic() > expires_at:
            self._mem.pop(key, None)
            return None
        return raw

    async def _set(self, key: str, raw: str, ttl_seconds: int) -> None:
        if self._redis is not None:
            try:
                await self._redis.set(key, raw, ex=ttl_seconds)
                return
            except Exception:  # pragma: no cover
                pass
        # Opportunistic janitor so the fallback cache cannot grow unbounded.
        if len(self._mem) > 512:
            now = time.monotonic()
            self._mem = {k: v for k, v in self._mem.items() if v[0] > now}
        self._mem[key] = (time.monotonic() + ttl_seconds, raw)
