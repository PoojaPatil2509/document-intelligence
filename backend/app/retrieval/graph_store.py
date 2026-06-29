"""Neo4j knowledge graph, derived from the OKF bundle, isolated per owner.

Concept files become `:Concept` nodes keyed by (owner, path); markdown links
become `:LINK` edges. Re-running is idempotent (MERGE).
"""

from __future__ import annotations

from neo4j import GraphDatabase

from app.config import settings
from app.okf.bundle import Bundle


class GraphStore:
    def __init__(self) -> None:
        self._driver = GraphDatabase.driver(
            settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
        )

    def close(self) -> None:
        self._driver.close()

    def upsert_bundle(self, bundle: Bundle, *, owner: str) -> dict:
        with self._driver.session() as session:
            for path, doc in bundle.docs.items():
                session.run(
                    """
                    MERGE (c:Concept {owner: $owner, path: $path})
                    SET c.type = $type, c.title = $title,
                        c.description = $description, c.resource = $resource,
                        c.tags = $tags
                    """,
                    owner=owner,
                    path=path,
                    type=doc.frontmatter.type,
                    title=doc.frontmatter.title,
                    description=doc.frontmatter.description,
                    resource=doc.frontmatter.resource,
                    tags=doc.frontmatter.tags,
                )
            edges = bundle.edges()
            for edge in edges:
                session.run(
                    """
                    MATCH (a:Concept {owner: $owner, path: $source})
                    MERGE (b:Concept {owner: $owner, path: $target})
                    MERGE (a)-[r:LINK]->(b)
                    SET r.label = $label
                    """,
                    owner=owner,
                    source=edge.source,
                    target=edge.target,
                    label=edge.label,
                )
        return {"nodes": len(bundle.docs), "edges": len(edges)}

    def neighbors(self, owner: str, path: str, limit: int = 25) -> list[dict]:
        with self._driver.session() as session:
            result = session.run(
                """
                MATCH (c:Concept {owner: $owner, path: $path})-[r:LINK]-(n:Concept)
                RETURN n.path AS path, n.title AS title, n.type AS type, r.label AS label
                LIMIT $limit
                """,
                owner=owner,
                path=path,
                limit=limit,
            )
            return [record.data() for record in result]
