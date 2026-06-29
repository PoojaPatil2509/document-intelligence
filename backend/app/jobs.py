"""Redis-backed ingestion job queue (producer side).

A lightweight Redis list is used as the queue. The worker (`app.worker`) consumes
it. Swap for ARQ/Celery later if you need retries, scheduling, or result storage.
"""

from __future__ import annotations

import json

import redis

from app.config import settings

INGEST_QUEUE = "okf:ingest"


def _client() -> redis.Redis:
    return redis.from_url(settings.redis_url)


def enqueue_ingest(path: str, *, owner: str, bundle_dir: str | None = None) -> None:
    """Queue a document for background ingestion + indexing (scoped to a user)."""
    payload = json.dumps({"path": str(path), "owner": owner, "bundle_dir": bundle_dir})
    _client().rpush(INGEST_QUEUE, payload)
