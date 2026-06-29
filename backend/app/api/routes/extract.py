"""POST /extract — pull structured info from the knowledge base per an instruction."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth.deps import get_current_user
from app.auth.models import User
from app.llm.client import LLMClient
from app.retrieval.retriever import retrieve

router = APIRouter(tags=["extract"])


class ExtractIn(BaseModel):
    instruction: str  # e.g. "list every person and their role"
    k: int = 8


@router.post("/extract")
def extract(body: ExtractIn, user: User = Depends(get_current_user)) -> dict:
    results = retrieve(body.instruction, owner=user.email, k=body.k)
    contexts = [r["text"] for r in results if r.get("text")]
    data = LLMClient().extract_structured(body.instruction, contexts)
    return {"result": data, "sources": [r["path"] for r in results]}
