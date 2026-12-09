"""Load sample docs, resolve versions, chunk, and produce an ingest report."""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings, get_settings
from app.ingest.chunking import chunk_document
from app.ingest.frontmatter import parse_document
from app.ingest.versions import resolve_latest
from app.models import ChunkLevel, DocumentChunk, DocumentMeta

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class IngestReport:
    documents_indexed: int
    chunks_total: int
    documents_by_team: dict[str, int]
    chunks_by_team: dict[str, int]
    skipped_documents: list[str] = field(default_factory=list)
    skipped_reasons: list[str] = field(default_factory=list)
    injection_flagged_chunk_ids: list[str] = field(default_factory=list)

    def summary_lines(self) -> list[str]:
        lines = [
            f"documents_indexed={self.documents_indexed}",
            f"chunks_total={self.chunks_total}",
            f"documents_by_team={self.documents_by_team}",
            f"chunks_by_team={self.chunks_by_team}",
        ]
        if self.skipped_documents:
            lines.append(f"skipped_documents={self.skipped_documents}")
        if self.injection_flagged_chunk_ids:
            lines.append(f"injection_flagged={self.injection_flagged_chunk_ids}")
        return lines


def load_documents_from_dir(docs_dir: Path) -> list[tuple[DocumentMeta, str]]:
    loaded: list[tuple[DocumentMeta, str]] = []
    for path in sorted(docs_dir.glob("*.md")):
        meta, body = parse_document(path)
        loaded.append((meta, body))
    return loaded


def build_chunks(
    metas: list[DocumentMeta],
    bodies_by_path: dict[Path, str],
    *,
    chunk_level: ChunkLevel,
) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for meta in metas:
        body = bodies_by_path[meta.source_path]
        doc_chunks = chunk_document(meta, body, chunk_level=chunk_level)
        for chunk in doc_chunks:
            if chunk.injection_sanitized:
                logger.warning(
                    "Injection-like text removed from chunk %s (source %s)",
                    chunk.chunk_id,
                    meta.source_path.name,
                )
        chunks.extend(doc_chunks)
    return chunks


def run_ingest(settings: Settings | None = None) -> tuple[list[DocumentChunk], IngestReport]:
    settings = settings or get_settings()
    loaded = load_documents_from_dir(settings.sample_docs_dir)
    bodies = {meta.source_path: body for meta, body in loaded}
    metas = [meta for meta, _ in loaded]
    kept, skipped = resolve_latest(metas)

    level: ChunkLevel = (
        "subsection" if settings.chunk_level == "subsection" else "chapter"
    )
    chunks = build_chunks(kept, bodies, chunk_level=level)

    doc_teams = Counter(d.team for d in kept)
    chunk_teams = Counter(c.team for c in chunks)
    flagged = [c.chunk_id for c in chunks if c.injection_sanitized]

    report = IngestReport(
        documents_indexed=len(kept),
        chunks_total=len(chunks),
        documents_by_team=dict(sorted(doc_teams.items())),
        chunks_by_team=dict(sorted(chunk_teams.items())),
        skipped_documents=[s.meta.source_path.name for s in skipped],
        skipped_reasons=[s.reason for s in skipped],
        injection_flagged_chunk_ids=flagged,
    )
    return chunks, report