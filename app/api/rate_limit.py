"""Per-key in-memory rate limiting for POST /ask."""

from __future__ import annotations

import time
from collections import defaultdict


class PerKeyRateLimiter:
    def __init__(self, *, max_per_minute: int) -> None:
        self._max_per_minute = max(1, max_per_minute)
        self._events: dict[str, list[float]] = defaultdict(list)

    def allow(self, key_id: str) -> bool:
        now = time.time()
        window_start = now - 60.0
        events = [stamp for stamp in self._events[key_id] if stamp > window_start]
        if len(events) >= self._max_per_minute:
            self._events[key_id] = events
            return False
        events.append(now)
        self._events[key_id] = events
        return True