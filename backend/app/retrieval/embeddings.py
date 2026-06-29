"""Pluggable, open-source embeddings.

Default `ollama` provider hits the same OpenAI-compatible endpoint as the LLM
(`nomic-embed-text`). The `local` provider runs `sentence-transformers` in-process
(install the `local-embeddings` extra and set EMBEDDING_MODEL to an ST model name).
"""

from __future__ import annotations

from typing import Protocol

from app.config import settings


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_one(self, text: str) -> list[float]: ...


class OpenAIEmbedder:
    """Embeddings via an OpenAI-compatible endpoint (Ollama, vLLM, LocalAI…)."""

    def __init__(self) -> None:
        from openai import OpenAI

        self._client = OpenAI(
            base_url=settings.embeddings_base_url, api_key=settings.llm_api_key
        )
        self.model = settings.embedding_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in response.data]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class LocalEmbedder:
    """In-process embeddings via sentence-transformers (no network)."""

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(settings.embedding_model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._model.encode(texts, normalize_embeddings=True).tolist()

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


def get_embedder() -> Embedder:
    if settings.embeddings_provider == "local":
        return LocalEmbedder()
    return OpenAIEmbedder()
