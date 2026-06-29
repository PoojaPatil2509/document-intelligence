# Open Knowledge Format (OKF) — how this project uses it

This project adopts **Google Cloud's Open Knowledge Format (OKF) v0.1** as its
canonical knowledge representation.

> Reference: [How the Open Knowledge Format can improve data sharing](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing)

## What OKF is

OKF is **just markdown + YAML + files**. A *bundle* is a directory of markdown
files; each file is a **concept**. It is deliberately minimally opinionated and
vendor-neutral — readable in any editor, renderable on GitHub, shippable as a
tarball or git repo.

- **One required frontmatter field: `type`.** Optional standardized fields:
  `title`, `description`, `resource`, `tags`, `timestamp`. Producers may add more.
- **The markdown body** holds the human- and machine-readable detail (schemas as
  tables, prose, etc.).
- **Relations are ordinary markdown links** between files. The set of links turns
  the directory into a **graph** richer than the filesystem hierarchy.
- **`index.md`** gives progressive disclosure as an agent navigates; **`log.md`**
  records change history.

Example concept file (`organization/acme-corp.md`):

```markdown
---
type: Organization
title: Acme Corp
description: A manufacturer of widgets headquartered in Portland.
resource: ./uploads/annual-report.pdf
tags: [manufacturing, customer]
timestamp: 2026-06-29T14:30:00Z
---

# Overview
Acme Corp reported $4.2M revenue in FY2025.

## Related
- headquartered_in: [Portland](location/portland.md)
- led_by: [Jane Doe](person/jane-doe.md)
```

## How we generate and use it

```
Document (PDF/DOCX/HTML/…)
   │  parse + chunk
   ▼
Open-source LLM "enrichment agent"  ──►  concepts (nodes) + links (edges)
   │  assemble + dedup
   ▼
OKF bundle on disk  ◄── the canonical, portable, shareable memory
   │
   ├── Knowledge graph (Neo4j)   : derived from the markdown links
   └── Vector index (pgvector)   : derived by embedding the concept files
```

- **Identity / dedup.** A concept's path is `{type-slug}/{title-slug}.md`, so the
  same real-world thing seen in different documents resolves to **one file**.
  Re-ingesting is idempotent; knowledge *compounds* rather than duplicating. This
  is the mechanism behind "link and store optimised memory."
- **Provenance.** Each concept's `resource` field (and `log.md`) points back to
  the source document it was extracted from.
- **Portability.** Because the bundle is plain files, it can be inspected,
  diffed, version-controlled, shared, and consumed by other tools or models — the
  core promise of OKF.

## Mapping in code

| OKF idea | Code |
|---|---|
| Concept file (frontmatter + body) | `ConceptDoc` / `Frontmatter` (`schema.py`) |
| Bundle (read/write/merge, index, log) | `Bundle` (`bundle.py`) |
| Markdown links → graph | `Bundle.edges()` → `GraphEdge` |
| Deterministic identity | `concept_path(type, title)` |
| Model output before assembly | `ConceptExtraction` / `ExtractedConcept` |

## Versioning

This tracks OKF **v0.1**. The path-derivation rule (`type` + `title` → file path)
is part of our identity contract; changing it is a breaking change to the
accumulated memory.
