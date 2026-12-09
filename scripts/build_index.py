"""Build or refresh the Chroma index from sample_docs (requires embedder)."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.clients.fakes import FakeEmbedder
from app.clients.openai_embedder import OpenAIEmbedder
from app.config import get_settings
from app.ingest.indexer import build_index

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fake",
        action="store_true",
        help="Use deterministic fake embeddings (no OpenAI call)",
    )
    args = parser.parse_args()

    settings = get_settings()
    embedder = FakeEmbedder() if args.fake else OpenAIEmbedder(settings)
    stats, _ = build_index(embedder, settings=settings)
    print(
        f"chunks_indexed={stats.chunks_indexed} "
        f"embeddings_computed={stats.embeddings_computed} "
        f"cache_hits={stats.embeddings_from_cache} "
        f"removed={stats.chunks_removed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())