"""CLI: chunk all current documents and print ingest report (no vector index yet)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ingest.pipeline import run_ingest

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def main() -> int:
    chunks, report = run_ingest()
    for line in report.summary_lines():
        print(line)
    print(f"sample_chunk_ids={[c.chunk_id for c in chunks[:3]]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())