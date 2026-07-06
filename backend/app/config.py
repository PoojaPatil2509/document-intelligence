"""Application settings, loaded from environment / .env."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Open-source LLM / SLM via an OpenAI-compatible endpoint
    # (Ollama default; also works with vLLM, LM Studio, LocalAI, llama.cpp server).
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "qwen2.5:7b"
    llm_api_key: str = "ollama"  # dummy token for local servers that ignore auth

    # Embeddings (open-source). provider: "ollama" | "local"
    embeddings_provider: str = "ollama"
    embeddings_base_url: str = "http://localhost:11434/v1"
    embedding_model: str = "nomic-embed-text"
    embedding_dim: int = 768  # nomic-embed-text = 768; change if you switch models

    # OKF bundle storage — the canonical, portable knowledge artifact
    okf_bundle_dir: str = "./data/okf"

    # Postgres + pgvector (vector index derived from the OKF bundle)
    database_url: str = "postgresql+psycopg://okf:okf@localhost:5432/okf"

    # Neo4j (knowledge graph derived from OKF markdown links)
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "okfpassword"

    # Redis (background ingestion queue)
    redis_url: str = "redis://localhost:6379/0"

    # Uploads (shared between api and worker)
    uploads_dir: str = "./data/uploads"

    # Live mode: a folder watcher auto-ingests files dropped into
    # <watch_dir>/<owner-email>/ — turning the system into a continuous pipeline.
    watch_dir: str = "./data/watch"
    watch_interval_seconds: int = 5

    # Auth
    jwt_secret: str = "change-me-in-production"
    access_token_expire_minutes: int = 1440


settings = Settings()
