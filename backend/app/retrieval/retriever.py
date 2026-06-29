"""Hybrid retrieval: vector search finds seed concepts, the knowledge graph
expands them by one hop. This is the graph-augmented RAG step that the OKF link
structure makes possible.
"""

from __future__ import annotations

from app.retrieval.embeddings import get_embedder
from app.retrieval.graph_store import GraphStore
from app.retrieval.vector_store import VectorStore


def retrieve(query: str, *, owner: str, k: int = 5, expand: bool = True) -> list[dict]:
    """Return relevant concepts for a query, scoped to one owner.

    Each result: {path, title, type, resource, text, via} where `via` is
    "vector" for direct hits or "graph" for graph-expanded neighbors.
    """
    embedding = get_embedder().embed_one(query)

    vector_store = VectorStore()
    seeds = vector_store.search(owner, embedding, k)
    results: dict[str, dict] = {s["path"]: {**s, "via": "vector"} for s in seeds}

    if expand and seeds:
        graph_store = GraphStore()
        try:
            neighbor_paths: set[str] = set()
            for seed in seeds:
                for n in graph_store.neighbors(owner, seed["path"]):
                    if n["path"] not in results:
                        neighbor_paths.add(n["path"])
        finally:
            graph_store.close()

        hydrated = vector_store.get_by_paths(owner, list(neighbor_paths))
        for path, row in hydrated.items():
            results.setdefault(path, {**row, "via": "graph"})

    return list(results.values())
