"""The Open Knowledge Format (OKF) — data model.

Aligned with Google Cloud's OKF v0.1: a bundle is a directory of markdown files
with YAML frontmatter, where each file is a *concept* and ordinary markdown links
between files form the knowledge graph. The only required frontmatter field is
`type`; the format is otherwise minimally opinionated.

Reference: https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing

Two families of models live here:

1. **OKF models** (`Frontmatter`, `ConceptDoc`, `GraphEdge`) — the persisted,
   portable representation. Serialization to/from markdown lives in
   `app.okf.bundle`.
2. **LLM extraction DTOs** (`ConceptLink`, `ExtractedConcept`,
   `ConceptExtraction`) — what the open-source enrichment model returns as JSON;
   `app.ingestion.extract` turns them into `ConceptDoc`s.

See SPEC.md for the human-readable specification.
"""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

#: OKF requires exactly one frontmatter field.
REQUIRED_FRONTMATTER_FIELD = "type"


# --------------------------------------------------------------------------- #
# Identity / paths — a concept's path within the bundle is its stable identity.
# The same type+title always maps to the same path, so re-ingesting or seeing a
# concept in another document dedups to one file (the bundle is the memory).
# --------------------------------------------------------------------------- #

def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "untitled"


def concept_path(type_: str, title: str) -> str:
    """Deterministic path, grouped by type dir (e.g. 'organization/acme-corp.md')."""
    return f"{slugify(type_)}/{slugify(title)}.md"


# --------------------------------------------------------------------------- #
# OKF models (persisted as markdown + YAML)
# --------------------------------------------------------------------------- #

class Frontmatter(BaseModel):
    # Minimally opinionated: producers may add their own fields.
    model_config = ConfigDict(extra="allow")

    type: str  # the one required field
    title: str | None = None
    description: str | None = None
    resource: str | None = None  # link back to the source (provenance)
    tags: list[str] = Field(default_factory=list)
    timestamp: datetime | None = None


class ConceptDoc(BaseModel):
    """One concept = one markdown file in the bundle."""

    path: str  # relative path within the bundle, e.g. "metric/weekly-active-users.md"
    frontmatter: Frontmatter
    body: str = ""  # markdown body (schema tables, prose, and links to other concepts)


class GraphEdge(BaseModel):
    """A derived edge: a markdown link from one concept file to another."""

    source: str  # source concept path
    target: str  # target concept path
    label: str | None = None  # the link's anchor text / relation


# --------------------------------------------------------------------------- #
# LLM extraction DTOs (open-source model returns these as JSON)
# --------------------------------------------------------------------------- #

class ConceptLink(BaseModel):
    target: str  # title of the related concept
    relation: str | None = None  # e.g. "works_for", "located_in"


class ExtractedConcept(BaseModel):
    type: str
    title: str
    description: str | None = None
    body: str | None = None  # optional markdown body
    tags: list[str] = Field(default_factory=list)
    links: list[ConceptLink] = Field(default_factory=list)


class ConceptExtraction(BaseModel):
    concepts: list[ExtractedConcept] = Field(default_factory=list)
