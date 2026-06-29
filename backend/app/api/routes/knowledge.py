"""Read-only knowledge endpoints for the UI's bundle/graph explorer.

These read straight from the per-user OKF bundle on disk (no DB needed), so they
work as soon as a document has been ingested.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.deps import get_current_user
from app.auth.models import User
from app.ingestion.pipeline import bundle_dir_for
from app.okf.bundle import Bundle

router = APIRouter(tags=["knowledge"])


def _load_bundle(user: User) -> Bundle:
    return Bundle(bundle_dir_for(user.email)).load()


@router.get("/concepts")
def list_concepts(user: User = Depends(get_current_user)) -> dict:
    bundle = _load_bundle(user)
    return {
        "concepts": [
            {
                "path": path,
                "type": doc.frontmatter.type,
                "title": doc.frontmatter.title,
                "description": doc.frontmatter.description,
                "resource": doc.frontmatter.resource,
                "tags": doc.frontmatter.tags,
            }
            for path, doc in bundle.docs.items()
        ]
    }


@router.get("/graph")
def graph(user: User = Depends(get_current_user)) -> dict:
    bundle = _load_bundle(user)
    return {
        "nodes": [
            {"path": path, "type": doc.frontmatter.type, "title": doc.frontmatter.title or path}
            for path, doc in bundle.docs.items()
        ],
        "edges": [
            {"source": e.source, "target": e.target, "label": e.label}
            for e in bundle.edges()
        ],
    }


@router.get("/concepts/{path:path}")
def get_concept(path: str, user: User = Depends(get_current_user)) -> dict:
    bundle = _load_bundle(user)
    doc = bundle.docs.get(path)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Concept not found")
    return {
        "path": path,
        "frontmatter": doc.frontmatter.model_dump(mode="json"),
        "body": doc.body,
        "links": [
            {"source": e.source, "target": e.target, "label": e.label}
            for e in bundle.edges()
            if e.source == path
        ],
    }
