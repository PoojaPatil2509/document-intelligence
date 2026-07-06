# OKF-RAG — Document Intelligence on the Open Knowledge Format

A production, multi-user system that ingests documents (PDF, DOCX, HTML, …),
**summarizes** them, **answers questions**, and **extracts** what you need — built
on Google Cloud's **Open Knowledge Format (OKF)** and a **knowledge graph** that
links and stores optimised, deduplicated memory across everything you ingest.

Powered entirely by **free, open-source LLMs/SLMs** (Ollama by default — Qwen2.5 /
Llama 3.1 / Phi) over an OpenAI-compatible API. No paid API keys.

---

## What makes this different: the Open Knowledge Format

Classic RAG stores opaque vector chunks — nothing is linked, deduplicated, or
portable. OKF-RAG instead extracts every document into an **OKF bundle**.

[Open Knowledge Format](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing)
(Google Cloud, v0.1) is **just markdown + YAML + files**: a directory of markdown
concept files, each with YAML frontmatter (only `type` is required), where
ordinary **markdown links between files form the knowledge graph**. It's portable,
vendor-neutral, human- and machine-readable, and shippable as a git repo or tarball.

We treat the **OKF bundle as the canonical knowledge artifact**; the graph and
vector index are *derived* from it:

```
Document (PDF/DOCX/HTML/…)
   │  parse + chunk
   ▼
Open-source LLM "enrichment agent"  ──►  concepts (nodes) + links (edges)
   │  assemble + dedup  (same concept across docs ⇒ one file)
   ▼
OKF bundle on disk  ◄── canonical, portable, shareable memory
   │
   ├── Knowledge graph (Neo4j)   : derived from markdown links
   └── Vector index (pgvector)   : derived by embedding concept files
   ▼
Open-source LLM  ──►  summarize · answer (cited) · extract
```

Because a concept's file path is derived from its `type` + `title`, the same
real-world thing seen in different documents collapses to **one file** — the
bundle dedups and compounds knowledge instead of piling up duplicate chunks. See
[`backend/app/okf/SPEC.md`](backend/app/okf/SPEC.md).

---

## Tech stack

| Layer | Choice |
|---|---|
| LLM / SLM | Open-source via OpenAI-compatible endpoint — **Ollama** default (Qwen2.5, Llama 3.1, Phi); swappable for vLLM / LM Studio |
| Embeddings | Open-source — Ollama `nomic-embed-text` (default) or local `sentence-transformers` |
| Knowledge format | **OKF** bundles (markdown + YAML) on disk |
| API | FastAPI (Python 3.12) |
| Vector index | Postgres + `pgvector` |
| Knowledge graph | Neo4j |
| Background ingestion | Redis-backed worker |
| Frontend | **Lovable** app (lovable.dev) connecting to the FastAPI backend |
| Infra | Docker Compose |

---

## Repository layout

```
backend/
  app/
    config.py            # settings (env-driven)
    main.py              # FastAPI app
    worker.py            # Redis-queue ingestion worker (parse->...->index)
    jobs.py              # enqueue ingestion jobs
    ingest.py            # CLI: python -m app.ingest <file>
    db.py                # shared SQLAlchemy engine/Base + init_db
    auth/                # users, JWT, register/login, get_current_user
    api/routes/          # /ingest /query /summarize /extract
    okf/
      schema.py          # ★ OKF data model (ConceptDoc, Frontmatter, edges)
      bundle.py          # ★ read/write/merge bundles; derive graph edges
      SPEC.md            # how we use Google's OKF
    llm/
      client.py          # open-source LLM client (OpenAI-compatible)
    ingestion/
      parsers.py         # PDF/DOCX/HTML/TXT/MD -> text
      chunking.py        # text -> overlapping chunks
      extract.py         # model concepts -> OKF concept files
      pipeline.py        # parse -> chunk -> enrich -> bundle -> index
    retrieval/
      embeddings.py      # pluggable open-source embedder (Ollama / local)
      vector_store.py    # pgvector index over concept files
      graph_store.py     # Neo4j graph from OKF links
      indexer.py         # derive both indexes from a bundle
      retriever.py       # hybrid retrieval: vector seeds + graph expansion
web/                     # Lovable app (managed via lovable.dev)               [TODO]
docker-compose.yml       # ollama, postgres+pgvector, neo4j, redis, api, worker
```

---

## Roadmap

- **Phase 1 — Foundation.** ✅ Repo, infra, config, OKF data model.
- **Phase 2 — Ingestion pipeline.** ✅ Parsers, chunking, open-source enrichment,
  end-to-end OKF bundle generation, pluggable embeddings, and the Redis worker.
- **Phase 3 — Derived indexes.** ✅ Embed concept files into pgvector; load the OKF
  link graph into Neo4j; both derived from (and kept in sync with) the bundle.
- **Phase 4 — Retrieval & API.** ✅ Hybrid (vector + graph) retrieval; `/ingest`,
  `/query`, `/summarize`, `/extract` endpoints; multi-user JWT auth with per-user
  bundle/index isolation.
- **Phase 5 — Lovable web app.** ✅ Upload + chat UI with inline citations and a
  graph/bundle explorer, built in Lovable against the API (see below).

---

## Quickstart (development)

```bash
cp .env.example .env
docker compose up --build               # ollama, postgres, neo4j, redis, api, worker

# Pull the open-source models into Ollama (first run only):
docker compose exec ollama ollama pull qwen2.5:7b
docker compose exec ollama ollama pull nomic-embed-text

# API at http://localhost:8000  (health: /health, docs: /docs)
# Neo4j browser at http://localhost:7474
```

Ingest a document. Without `--index` it just writes the OKF bundle (markdown under
`./data/okf`); with `--index` it also derives the pgvector + Neo4j indexes:

```bash
# OKF bundle only:
docker compose exec api python -m app.ingest /app/data/your-doc.pdf
# bundle + derived indexes (pgvector + Neo4j):
docker compose exec api python -m app.ingest /app/data/your-doc.pdf --index
```

For background processing at scale, enqueue jobs onto the Redis queue
(`app.jobs.enqueue_ingest`) and the `worker` service runs parse → … → index per
document. Either way, the generated bundle is just markdown you can open or
`git diff`.

### Live mode (continuous auto-ingest)

Beyond manual upload, a **folder watcher** (`watcher` service, part of
`docker compose up`) makes it a continuous pipeline: drop files into
`data/watch/<your-email>/` and they're auto-ingested and indexed — no API call.

```bash
mkdir -p data/watch/me@example.com
cp report.pdf data/watch/me@example.com/     # auto-detected within a few seconds
# watcher enqueues -> worker parses/enriches/indexes -> appears under Knowledge.
# Processed files move to data/watch/me@example.com/_processed/ (no re-ingest).
```

Point the watch folder at a synced directory (Dropbox/OneDrive/a network share)
and new documents flow into the knowledge base automatically.

### Use the API

All data is isolated per user. Register, log in, then call the endpoints with the
returned bearer token:

```bash
BASE=http://localhost:8000

# 1. Register (or /auth/login) -> returns an access token
TOKEN=$(curl -s $BASE/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"me@example.com","password":"secret"}' | jq -r .access_token)

# 2. Upload a document (queued for the worker to ingest + index)
curl -s $BASE/ingest -H "Authorization: Bearer $TOKEN" -F file=@your-doc.pdf

# 3. Ask a grounded, cited question (hybrid vector + graph retrieval)
curl -s $BASE/query -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"What were the FY2025 results?"}'

# 4. Summarize the knowledge base (optionally focused by a query)
curl -s $BASE/summarize -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}'

# 5. Extract structured info
curl -s $BASE/extract -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"instruction":"list every organization and its location"}'
```

Interactive docs (try-it-out) at `http://localhost:8000/docs`.

### Web app (Lovable)

The frontend is built in **Lovable** (TanStack Start + Tailwind + shadcn) as a
pure client of this API — Upload, Ask (cited answers), Summarize, Extract, and an
OKF **Knowledge** explorer with an interactive concept graph.

- Editor:  https://lovable.dev/projects/911e3078-1fdb-410a-885c-4d38c95afc71
- Preview: https://id-preview--911e3078-1fdb-410a-885c-4d38c95afc71.lovable.app

The API base URL lives in `src/config.ts` (`API_BASE_URL`, default
`http://localhost:8000`). ⚠️ The **hosted** preview runs in the cloud and cannot
reach `localhost` on your machine — to use it against your local backend, expose
the API with a tunnel (e.g. `ngrok http 8000`) and set `API_BASE_URL` to that
public URL, or deploy the backend. CORS is already permissive for dev.

### Run without Docker

You need an OpenAI-compatible LLM server. Install [Ollama](https://ollama.com),
then:

```bash
ollama pull qwen2.5:7b && ollama pull nomic-embed-text
cd backend && pip install -e .
uvicorn app.main:app --reload
python -m app.ingest path/to/doc.pdf
```

---

## Status

Phases 1–2 in place: documents flow end-to-end into a portable OKF bundle using a
free, local model. Derived indexes (pgvector + Neo4j), the retrieval API, and the
Lovable frontend follow in Phases 3–5.
