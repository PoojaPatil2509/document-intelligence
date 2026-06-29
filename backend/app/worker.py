"""Background ingestion worker (consumer side).

Blocks on the Redis ingest queue and, for each job, runs the full pipeline:

    parse -> chunk -> enrich (open-source LLM) -> OKF bundle ->
    derive pgvector index + Neo4j graph

Producers enqueue jobs via `app.jobs.enqueue_ingest`.
"""

from __future__ import annotations

import json

import redis

from app.config import settings
from app.ingestion.pipeline import ingest_and_index
from app.jobs import INGEST_QUEUE


def main() -> None:
    client = redis.from_url(settings.redis_url)
    print(f"OKF worker listening on '{INGEST_QUEUE}' …")
    while True:
        item = client.blpop(INGEST_QUEUE, timeout=5)
        if item is None:
            continue
        _, payload = item
        job = json.loads(payload)
        path = job.get("path")
        try:
            result = ingest_and_index(
                path, owner=job["owner"], bundle_dir=job.get("bundle_dir")
            )
            print(f"indexed {path}: {result}")
        except Exception as exc:  # keep the worker alive on per-job failures
            print(f"job failed for {path}: {exc!r}")


if __name__ == "__main__":
    main()
