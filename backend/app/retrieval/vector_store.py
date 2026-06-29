"""pgvector-backed vector index over OKF concept files.

One row per (owner, concept path) so semantic retrieval is isolated per user and
mirrors the bundle's dedup. Uses the shared engine/Base from `app.db`.
"""

from __future__ import annotations

from sqlalchemy import Column, String, Text, select
from sqlalchemy import text as sa_text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from pgvector.sqlalchemy import Vector

from app.config import settings
from app.db import Base, engine


class ConceptRow(Base):
    __tablename__ = "concepts"

    owner = Column(String, primary_key=True)  # per-user isolation
    path = Column(String, primary_key=True)  # OKF bundle path = stable identity
    type = Column(String)
    title = Column(String)
    resource = Column(String, nullable=True)
    text = Column(Text)
    embedding = Column(Vector(settings.embedding_dim))


def _to_dict(row: ConceptRow) -> dict:
    return {
        "path": row.path,
        "type": row.type,
        "title": row.title,
        "resource": row.resource,
        "text": row.text,
    }


class VectorStore:
    def __init__(self) -> None:
        self.engine = engine

    def init(self) -> None:
        """Ensure the pgvector extension and tables exist. Idempotent."""
        with self.engine.begin() as conn:
            conn.execute(sa_text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(self.engine)

    def upsert_concept(
        self,
        *,
        owner: str,
        path: str,
        type: str,
        title: str,
        resource: str | None,
        text: str,
        embedding: list[float],
    ) -> None:
        stmt = pg_insert(ConceptRow).values(
            owner=owner,
            path=path,
            type=type,
            title=title,
            resource=resource,
            text=text,
            embedding=embedding,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["owner", "path"],
            set_={
                "type": stmt.excluded.type,
                "title": stmt.excluded.title,
                "resource": stmt.excluded.resource,
                "text": stmt.excluded.text,
                "embedding": stmt.excluded.embedding,
            },
        )
        with Session(self.engine) as session:
            session.execute(stmt)
            session.commit()

    def search(self, owner: str, embedding: list[float], k: int = 5) -> list[dict]:
        """Return the k nearest concepts (for this owner) by cosine distance."""
        with Session(self.engine) as session:
            stmt = (
                select(ConceptRow)
                .where(ConceptRow.owner == owner)
                .order_by(ConceptRow.embedding.cosine_distance(embedding))
                .limit(k)
            )
            return [_to_dict(row) for row in session.scalars(stmt).all()]

    def get_by_paths(self, owner: str, paths: list[str]) -> dict[str, dict]:
        """Fetch concept rows by path (used to hydrate graph-expanded neighbors)."""
        if not paths:
            return {}
        with Session(self.engine) as session:
            stmt = select(ConceptRow).where(
                ConceptRow.owner == owner, ConceptRow.path.in_(paths)
            )
            return {row.path: _to_dict(row) for row in session.scalars(stmt).all()}
