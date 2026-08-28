"""Tiny TTL disk cache.

stats.nba.com is slow (~1-2s/call) and rate-limits aggressively. Caching keeps the
demo snappy and keeps us from getting temporarily banned during a live interview.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from platformdirs import user_cache_dir

_CACHE_DIR = Path(user_cache_dir("nba-mcp-server"))
_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _key(namespace: str, params: dict[str, Any]) -> Path:
    blob = json.dumps(params, sort_keys=True, default=str)
    digest = hashlib.sha256(f"{namespace}:{blob}".encode()).hexdigest()[:32]
    return _CACHE_DIR / f"{namespace}.{digest}.json"


def cached(namespace: str, params: dict[str, Any], ttl_seconds: int, producer: Callable[[], Any]) -> Any:
    """Return a cached value for (namespace, params) or compute and store it."""
    path = _key(namespace, params)
    if path.exists() and (time.time() - path.stat().st_mtime) < ttl_seconds:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass  # fall through and recompute

    value = producer()
    try:
        path.write_text(json.dumps(value, default=str), encoding="utf-8")
    except OSError:
        pass  # cache is best-effort
    return value


def clear() -> int:
    """Delete every cache file. Returns the number of files removed."""
    removed = 0
    for f in _CACHE_DIR.glob("*.json"):
        try:
            f.unlink()
            removed += 1
        except OSError:
            pass
    return removed
