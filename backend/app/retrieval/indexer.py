"""Derive the pgvector index and Neo4j graph from an OKF bundle (per owner)."""

from __future__ import annotations

from app.okf.bundle import Bundle
from app.okf.schema import ConceptDoc
from app.retrieval.embeddings import Embedder, get_embedder
from app.retrieval.graph_store import GraphStore
from app.retrieval.vector_store import VectorStore


def concept_text(doc: ConceptDoc) -> str:
    """The text we embed for a concept: title + description + body."""
    parts = [doc.frontmatter.title or "", doc.frontmatter.description or "", doc.body or ""]
    return "\n\n".join(p for p in parts if p).strip()


def index_bundle(
    bundle: Bundle,
    *,
    owner: str,
    embedder: Embedder | None = None,
    vector_store: VectorStore | None = None,
    graph_store: GraphStore | None = None,
) -> dict:
    embedder = embedder or get_embedder()
    vector_store = vector_store or VectorStore()
    graph_store = graph_store or GraphStore()

    # --- vector index ---
    items = [(path, doc, concept_text(doc)) for path, doc in bundle.docs.items()]
    embeddings = embedder.embed([text for _, _, text in items]) if items else []
    vector_store.init()
    for (path, doc, text), embedding in zip(items, embeddings):
        vector_store.upsert_concept(
            owner=owner,
            path=path,
            type=doc.frontmatter.type,
            title=doc.frontmatter.title or path,
            resource=doc.frontmatter.resource,
            text=text,
            embedding=embedding,
        )

    # --- knowledge graph ---
    try:
        graph_stats = graph_store.upsert_bundle(bundle, owner=owner)
    finally:
        graph_store.close()

    return {"vectors": len(items), **graph_stats}
