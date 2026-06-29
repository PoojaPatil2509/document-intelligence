"""FastAPI entrypoint.

Phase 4: auth + the retrieval/query/summarize/extract endpoints.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.extract import router as extract_router
from app.api.routes.ingest import router as ingest_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.query import router as query_router
from app.api.routes.summarize import router as summarize_router
from app.auth.router import router as auth_router
from app.config import settings
from app.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Best-effort: don't crash the app (e.g. /health) if Postgres isn't up yet.
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        print(f"init_db skipped/failed: {exc!r}")
    yield


app = FastAPI(
    title="OKF-RAG",
    version="0.1.0",
    description="Document intelligence on the Open Knowledge Format with a knowledge-graph memory layer.",
    lifespan=lifespan,
)

# Bearer-token auth (no cookies), so a permissive CORS policy is fine for dev.
# Lock `allow_origins` down to your frontend origin in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)

app.include_router(auth_router)
app.include_router(ingest_router)
app.include_router(query_router)
app.include_router(summarize_router)
app.include_router(extract_router)
app.include_router(knowledge_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def root() -> dict[str, object]:
    return {
        "service": "OKF-RAG",
        "llm": {"model": settings.llm_model, "endpoint": settings.llm_base_url},
        "embeddings": {
            "provider": settings.embeddings_provider,
            "model": settings.embedding_model,
        },
        "endpoints": [
            "/auth/register",
            "/auth/login",
            "/ingest",
            "/query",
            "/summarize",
            "/extract",
            "/concepts",
            "/graph",
        ],
        "docs": "/docs",
        "phase": "4 - retrieval & API",
    }
