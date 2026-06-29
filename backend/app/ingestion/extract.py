"""Turn the open-source model's flat concept extraction into OKF concept files,
and add them to a bundle (with markdown links between concepts forming the graph).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from app.okf.bundle import Bundle
from app.okf.schema import (
    ConceptDoc,
    ConceptExtraction,
    Frontmatter,
    concept_path,
)

if TYPE_CHECKING:
    from app.llm.client import LLMClient


def _render_links(links, title_to_path: dict[str, str]) -> str:
    """Render resolved concept links as a markdown '## Related' section."""
    rendered = []
    for link in links:
        target_path = title_to_path.get(link.target)
        if not target_path:
            continue  # unresolved target (not extracted in this batch) — skip
        relation = link.relation or "related_to"
        rendered.append(f"- {relation}: [{link.target}]({target_path})")
    if not rendered:
        return ""
    return "## Related\n" + "\n".join(rendered)


def concepts_to_docs(
    extraction: ConceptExtraction,
    *,
    source_resource: str,
    timestamp: datetime,
) -> list[ConceptDoc]:
    title_to_path = {
        c.title: concept_path(c.type, c.title) for c in extraction.concepts
    }
    docs: list[ConceptDoc] = []
    for c in extraction.concepts:
        body_parts = [p for p in (c.body or "", _render_links(c.links, title_to_path)) if p]
        docs.append(
            ConceptDoc(
                path=concept_path(c.type, c.title),
                frontmatter=Frontmatter(
                    type=c.type,
                    title=c.title,
                    description=c.description,
                    resource=source_resource,
                    tags=c.tags,
                    timestamp=timestamp,
                ),
                body="\n\n".join(body_parts).strip(),
            )
        )
    return docs


def ingest_text_to_bundle(
    text: str,
    *,
    bundle: Bundle,
    source_resource: str,
    client: LLMClient | None = None,
) -> ConceptExtraction:
    """Extract concepts from a chunk and merge them into the bundle."""
    if client is None:
        from app.llm.client import LLMClient

        client = LLMClient()
    extraction = client.extract_concepts(text)
    timestamp = datetime.now(timezone.utc)
    for doc in concepts_to_docs(
        extraction, source_resource=source_resource, timestamp=timestamp
    ):
        bundle.add(doc)
    return extraction
