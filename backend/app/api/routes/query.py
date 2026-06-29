"""POST /query — hybrid retrieval + grounded, cited answer."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth.deps import get_current_user
from app.auth.models import User
from app.llm.client import LLMClient
from app.retrieval.retriever import retrieve

router = APIRouter(tags=["query"])


class QueryIn(BaseModel):
    question: str
    k: int = 5


@router.post("/query")
def query(body: QueryIn, user: User = Depends(get_current_user)) -> dict:
    results = retrieve(body.question, owner=user.email, k=body.k)
    contexts = [r["text"] for r in results if r.get("text")]
    answer = LLMClient().answer(body.question, contexts)
    return {
        "answer": answer["answer"],
        "cited_sources": answer["cited_sources"],
        "sources": [
            {
                "path": r["path"],
                "title": r.get("title"),
                "resource": r.get("resource"),
                "via": r.get("via"),
            }
            for r in results
        ],
    }
