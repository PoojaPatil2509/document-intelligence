"""OKF bundle: read/write a directory of markdown+YAML concept files, and derive
the knowledge-graph edges from the markdown links between them.

The bundle *is* the canonical knowledge store. Postgres/pgvector and Neo4j are
later-phase indexes derived from it.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from app.okf.schema import ConceptDoc, Frontmatter, GraphEdge

# Matches markdown links to local .md files: [anchor](some/path.md)  (not http(s)://)
_LINK_RE = re.compile(r"\[([^\]]+)\]\((?!https?://)([^)]+\.md)\)")

_RESERVED = {"index.md", "log.md"}


def to_markdown(doc: ConceptDoc) -> str:
    """Serialize a concept to a markdown file with YAML frontmatter."""
    fm = doc.frontmatter.model_dump(exclude_none=True)
    ts = fm.get("timestamp")
    if isinstance(ts, datetime):
        fm["timestamp"] = ts.isoformat()
    if fm.get("tags") == []:
        fm.pop("tags", None)
    yaml_block = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{yaml_block}\n---\n\n{doc.body.strip()}\n"


def from_markdown(path: str, text: str) -> ConceptDoc:
    """Parse a markdown file (with optional YAML frontmatter) into a ConceptDoc."""
    if text.lstrip().startswith("---"):
        _, fm_raw, body = text.split("---", 2)
        data = yaml.safe_load(fm_raw) or {}
    else:
        data, body = {}, text
    data.setdefault("type", "Unknown")
    return ConceptDoc(path=path, frontmatter=Frontmatter(**data), body=body.strip())


class Bundle:
    """An OKF bundle rooted at a directory on disk."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.docs: dict[str, ConceptDoc] = {}
        self.log_lines: list[str] = []

    # --- mutation ---------------------------------------------------------- #

    def add(self, doc: ConceptDoc) -> None:
        """Add a concept, merging into an existing one at the same path (dedup)."""
        existing = self.docs.get(doc.path)
        if existing is None:
            self.docs[doc.path] = doc
            return
        # Merge: union tags, append genuinely-new body, refresh timestamp/description.
        existing.frontmatter.tags = sorted(
            set(existing.frontmatter.tags) | set(doc.frontmatter.tags)
        )
        if doc.frontmatter.description and not existing.frontmatter.description:
            existing.frontmatter.description = doc.frontmatter.description
        if doc.body and doc.body not in existing.body:
            existing.body = f"{existing.body}\n\n{doc.body}".strip()
        existing.frontmatter.timestamp = (
            doc.frontmatter.timestamp or existing.frontmatter.timestamp
        )

    def append_log(self, message: str) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        self.log_lines.append(f"- {ts} — {message}")

    # --- graph derivation -------------------------------------------------- #

    def edges(self) -> list[GraphEdge]:
        """Derive graph edges from markdown links between concept files."""
        out: list[GraphEdge] = []
        for source, doc in self.docs.items():
            for match in _LINK_RE.finditer(doc.body):
                label, target = match.group(1), match.group(2).lstrip("/")
                out.append(GraphEdge(source=source, target=target, label=label))
        return out

    # --- IO ---------------------------------------------------------------- #

    def load(self) -> "Bundle":
        if not self.root.exists():
            return self
        for fp in self.root.rglob("*.md"):
            rel = fp.relative_to(self.root).as_posix()
            if rel in _RESERVED:
                continue
            self.docs[rel] = from_markdown(rel, fp.read_text(encoding="utf-8"))
        return self

    def write(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for path, doc in self.docs.items():
            fp = self.root / path
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(to_markdown(doc), encoding="utf-8")
        self._write_index()
        if self.log_lines:
            log_fp = self.root / "log.md"
            with log_fp.open("a", encoding="utf-8") as fh:
                fh.write("\n".join(self.log_lines) + "\n")
            self.log_lines.clear()

    def _write_index(self) -> None:
        """Write a top-level index.md listing concepts grouped by type."""
        by_type: dict[str, list[ConceptDoc]] = {}
        for doc in self.docs.values():
            by_type.setdefault(doc.frontmatter.type, []).append(doc)
        lines = ["---", "type: Index", "title: Knowledge Bundle", "---", "", "# Concepts", ""]
        for type_, docs in sorted(by_type.items()):
            lines.append(f"## {type_}")
            for doc in sorted(docs, key=lambda d: d.path):
                title = doc.frontmatter.title or doc.path
                lines.append(f"- [{title}]({doc.path})")
            lines.append("")
        (self.root / "index.md").write_text("\n".join(lines), encoding="utf-8")
