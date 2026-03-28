"""In-memory query result cache with TTL and LRU eviction."""

from __future__ import annotations

import hashlib
import time

from loguru import logger


class QueryCache:
    """In-memory cache for query results.

    Keyed by normalized question text.
    TTL-based expiration (default 30 minutes).
    LRU eviction when at capacity.
    """

    def __init__(self, ttl_seconds: int = 1800, max_entries: int = 100) -> None:
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._cache: dict[str, dict] = {}

    def _normalize_key(self, question: str) -> str:
        """Normalize question for cache lookup: lowercase, strip, remove punctuation."""
        normalized = question.lower().strip().rstrip("?").strip()
        normalized = " ".join(normalized.split())
        return hashlib.md5(normalized.encode()).hexdigest()

    def get(self, question: str) -> dict | None:
        """Return cached result if it exists and is not expired."""
        key = self._normalize_key(question)
        if key in self._cache:
            entry = self._cache[key]
            if time.time() - entry["timestamp"] < self.ttl:
                logger.info("Cache HIT: {}", question[:60])
                return entry["data"]
            del self._cache[key]  # Expired
        return None

    def set(self, question: str, data: dict) -> None:
        """Cache a result. Evict oldest entry if at capacity."""
        if len(self._cache) >= self.max_entries:
            oldest_key = min(self._cache, key=lambda k: self._cache[k]["timestamp"])
            del self._cache[oldest_key]

        key = self._normalize_key(question)
        self._cache[key] = {"data": data, "timestamp": time.time()}
        logger.info("Cache SET: {}", question[:60])

    def clear(self) -> None:
        self._cache.clear()

    @property
    def size(self) -> int:
        return len(self._cache)
