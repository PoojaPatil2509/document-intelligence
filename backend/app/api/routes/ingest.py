"""POST /ingest — upload a document; the worker ingests + indexes it."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.auth.deps import get_current_user
from app.auth.models import User
from app.config import settings
from app.ingestion.parsers import SUPPORTED_SUFFIXES
from app.jobs import enqueue_ingest
from app.okf.schema import slugify

router = APIRouter(tags=["ingest"])


@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest(
    file: UploadFile = File(...), user: User = Depends(get_current_user)
) -> dict:
    filename = file.filename or "upload"
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Unsupported file type {suffix!r}. Supported: {sorted(SUPPORTED_SUFFIXES)}",
        )

    owner = user.email
    dest_dir = Path(settings.uploads_dir) / slugify(owner)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / Path(filename).name
    dest.write_bytes(await file.read())

    enqueue_ingest(str(dest), owner=owner)
    return {"status": "queued", "file": filename}
