"""End-to-end ingestion: document -> OKF bundle -> derived indexes.

- `ingest_to_bundle`: parse -> chunk -> enrich -> write the OKF bundle (Phase 2).
- `ingest_path`: convenience returning just the stats (used by the CLI).
- `ingest_and_index`: also derive the pgvector index + Neo4j graph (Phase 3).

Everything is scoped to an `owner` (a user) so bundles and indexes are isolated
per user (Phase 4). The OKF bundle is the source of truth.
"""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.ingestion.chunking import chunk_text
from app.ingestion.extract import ingest_text_to_bundle
from app.ingestion.parsers import parse_file
from app.llm.client import LLMClient
from app.okf.bundle import Bundle
from app.okf.schema import slugify


def bundle_dir_for(owner: str, bundle_dir: str | None = None) -> str:
    """Per-user bundle directory (override with an explicit dir)."""
    if bundle_dir:
        return bundle_dir
    return str(Path(settings.okf_bundle_dir) / slugify(owner))


def ingest_to_bundle(
    path: str | Path, *, owner: str, bundle_dir: str | None = None
) -> tuple[Bundle, dict]:
    """Parse a document, extract OKF concepts per chunk, and write the bundle."""
    path = Path(path)
    text = parse_file(path)
    chunks = chunk_text(text)

    bundle = Bundle(bundle_dir_for(owner, bundle_dir)).load()
    client = LLMClient()

    total_concepts = 0
    for chunk in chunks:
        extraction = ingest_text_to_bundle(
            chunk, bundle=bundle, source_resource=str(path), client=client
        )
        total_concepts += len(extraction.concepts)

    bundle.append_log(
        f"ingested {path.name}: {len(chunks)} chunks, +{total_concepts} concept mentions"
    )
    bundle.write()

    stats = {
        "source": str(path),
        "owner": owner,
        "chunks": len(chunks),
        "concepts_extracted": total_concepts,
        "concept_files": len(bundle.docs),
        "graph_edges": len(bundle.edges()),
        "bundle_dir": str(bundle.root),
    }
    return bundle, stats


def ingest_path(path: str | Path, *, owner: str, bundle_dir: str | None = None) -> dict:
    """Phase 2 only: ingest into the OKF bundle and return stats."""
    _, stats = ingest_to_bundle(path, owner=owner, bundle_dir=bundle_dir)
    return stats


def ingest_and_index(
    path: str | Path, *, owner: str, bundle_dir: str | None = None
) -> dict:
    """Phase 2 + 3: ingest into the bundle, then derive pgvector + Neo4j indexes."""
    from app.retrieval.indexer import index_bundle

    bundle, stats = ingest_to_bundle(path, owner=owner, bundle_dir=bundle_dir)
    stats["indexed"] = index_bundle(bundle, owner=owner)
    return stats
