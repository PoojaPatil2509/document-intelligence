"""Chunk text into overlapping, paragraph-aware passages for the enrichment model."""

from __future__ import annotations


def chunk_text(text: str, *, max_chars: int = 4000, overlap: int = 400) -> list[str]:
    """Greedily pack paragraphs into chunks up to ``max_chars`` with ``overlap``.

    Paragraph boundaries are preferred; a single oversized paragraph is hard-split.
    """
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            flush()
            for i in range(0, len(para), max_chars - overlap):
                chunks.append(para[i : i + max_chars])
            continue
        if len(current) + len(para) + 2 > max_chars:
            flush()
            # seed the next chunk with a tail of the previous one for context
            if chunks and overlap:
                current = chunks[-1][-overlap:] + "\n\n"
        current += para + "\n\n"

    flush()
    return chunks
