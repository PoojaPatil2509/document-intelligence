"""CLI: ingest a document into the OKF bundle.

Usage:
    python -m app.ingest <path-to-document> [--bundle <dir>]

Requires an OpenAI-compatible LLM endpoint to be running (Ollama by default).
"""

from __future__ import annotations

import argparse
import json

from app.ingestion.pipeline import ingest_and_index, ingest_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a document into the OKF bundle.")
    parser.add_argument("path", help="Path to a PDF / DOCX / HTML / TXT / MD file")
    parser.add_argument("--owner", default="cli-user", help="Owner/user to scope this ingest to")
    parser.add_argument("--bundle", default=None, help="OKF bundle directory (overrides config)")
    parser.add_argument(
        "--index",
        action="store_true",
        help="Also derive the pgvector + Neo4j indexes (needs those services up)",
    )
    args = parser.parse_args()

    if args.index:
        result = ingest_and_index(args.path, owner=args.owner, bundle_dir=args.bundle)
    else:
        result = ingest_path(args.path, owner=args.owner, bundle_dir=args.bundle)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
