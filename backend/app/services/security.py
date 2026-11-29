"""Process-local abuse controls and structured security logging."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from app.core.config import Settings


logger = logging.getLogger("resolveai.security")


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = max(1, retry_after)
        super().__init__("Rate limit exceeded.")


class SlidingWindowLimiter:
    """Small single-process limiter; use a shared store before multi-worker deployment."""

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            events = self._events[key]
            cutoff = now - window_seconds
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                raise RateLimitExceeded(int(max(1, window_seconds - (now - events[0]))))
            events.append(now)


request_limiter = SlidingWindowLimiter()


class GeminiBudget:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._day = ""
        self._count = 0
        self._semaphore: threading.BoundedSemaphore | None = None
        self._concurrency = 0

    @contextmanager
    def call(self, settings: Settings) -> Iterator[None]:
        day = datetime.now(timezone.utc).date().isoformat()
        with self._lock:
            if day != self._day:
                self._day, self._count = day, 0
            if self._count >= settings.global_gemini_daily_budget:
                raise RateLimitExceeded(60)
            if self._semaphore is None or self._concurrency != settings.gemini_concurrency_limit:
                self._semaphore = threading.BoundedSemaphore(settings.gemini_concurrency_limit)
                self._concurrency = settings.gemini_concurrency_limit
            self._count += 1
            semaphore = self._semaphore
        if not semaphore.acquire(blocking=False):
            with self._lock:
                self._count = max(0, self._count - 1)
            raise RateLimitExceeded(1)
        try:
            yield
        finally:
            semaphore.release()


gemini_budget = GeminiBudget()


def client_ip(request) -> str:
    # Forwarded headers are intentionally ignored until a trusted proxy is configured.
    return request.client.host if request.client else "unknown"
