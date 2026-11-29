"""Short-lived cache of step-1 results (profile + crawled pages), so demo runs don't crawl again."""

from __future__ import annotations

import time
from typing import Any

TTL_S = 6 * 3600
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def put(run_id: str, website: str, profile: dict[str, Any], pages: list[Any], quality: dict[str, Any] | None = None) -> None:
    now = time.time()
    for k in [k for k, (t, _) in _CACHE.items() if now - t > TTL_S]:
        _CACHE.pop(k, None)
    _CACHE[run_id] = (now, {"website": website, "profile": profile, "pages": pages, "quality": quality})


def get(run_id: str) -> dict[str, Any] | None:
    hit = _CACHE.get(run_id)
    if not hit or time.time() - hit[0] > TTL_S:
        return None
    return hit[1]
