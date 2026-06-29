"""POST /summarize — summarize the knowledge base (optionally focused by a query)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth.deps import get_current_user
from app.auth.models import User
from app.ingestion.pipeline import bundle_dir_for
from app.llm.client import LLMClient
from app.okf.bundle import Bundle
from app.retrieval.indexer import concept_text
from app.retrieval.retriever import retrieve

router = APIRouter(tags=["summarize"])


class SummarizeIn(BaseModel):
    query: str | None = None  # optional focus; omit to summarize the whole bundle
    max_concepts: int = 20


@router.post("/summarize")
def summarize(body: SummarizeIn, user: User = Depends(get_current_user)) -> dict:
    if body.query:
        results = retrieve(body.query, owner=user.email, k=body.max_concepts)
        texts = [r["text"] for r in results if r.get("text")]
    else:
        bundle = Bundle(bundle_dir_for(user.email)).load()
        texts = [concept_text(d) for d in list(bundle.docs.values())[: body.max_concepts]]

    if not texts:
        return {"summary": "", "concepts_used": 0}

    summary = LLMClient().summarize("\n\n---\n\n".join(texts))
    return {"summary": summary, "concepts_used": len(texts)}
