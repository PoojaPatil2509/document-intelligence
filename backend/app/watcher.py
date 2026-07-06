"""Live mode — watch a folder and auto-ingest documents as they arrive.

Drop a file into  <WATCH_DIR>/<owner-email>/yourfile.pdf  and it is enqueued for
ingestion automatically (no manual upload). This turns the system into a
continuous pipeline: files in -> knowledge out. Processed files are moved to
<owner-email>/_processed/ so they aren't re-ingested.

Runs as its own service:  python -m app.watcher

Uses polling (not inotify) because filesystem events are unreliable across
Docker bind mounts on Windows/WSL. A file is only ingested once its size has
stayed constant across two scans, so half-written uploads aren't picked up early.
"""

from __future__ import annotations

import time
from pathlib import Path

from app.config import settings
from app.ingestion.parsers import SUPPORTED_SUFFIXES
from app.jobs import enqueue_ingest

_PROCESSED = "_processed"


def _owner_dirs(root: Path):
    for entry in root.iterdir():
        if entry.is_dir() and not entry.name.startswith("_"):
            yield entry


def scan_once(root: Path, sizes: dict[str, int]) -> None:
    for owner_dir in _owner_dirs(root):
        owner = owner_dir.name  # the owner's email = the subfolder name
        for f in owner_dir.iterdir():
            if not f.is_file() or f.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            key = str(f)
            size = f.stat().st_size
            if sizes.get(key) != size:
                # size changed since last scan → still being written; wait
                sizes[key] = size
                continue
            # stable → enqueue for the worker, then move aside
            enqueue_ingest(str(f), owner=owner)
            processed_dir = owner_dir / _PROCESSED
            processed_dir.mkdir(parents=True, exist_ok=True)
            try:
                f.rename(processed_dir / f.name)
            except OSError:
                pass
            sizes.pop(key, None)
            print(f"[watcher] queued {f.name} for {owner}")


def main() -> None:
    root = Path(settings.watch_dir)
    root.mkdir(parents=True, exist_ok=True)
    print(
        f"[watcher] live — watching {root} every {settings.watch_interval_seconds}s "
        f"(drop files into {root}/<your-email>/)"
    )
    sizes: dict[str, int] = {}
    while True:
        try:
            scan_once(root, sizes)
        except Exception as exc:  # keep the watcher alive on transient errors
            print(f"[watcher] error: {exc!r}")
        time.sleep(settings.watch_interval_seconds)


if __name__ == "__main__":
    main()
