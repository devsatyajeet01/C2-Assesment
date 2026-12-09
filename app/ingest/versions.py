"""Pick the latest version of each doc_id for indexing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import DocumentMeta

_VERSION_PART = re.compile(r"\d+")


def version_key(version: str) -> tuple[int, ...]:
    """Turn '3.1' or '4.0' into a comparable tuple (3, 1)."""
    parts = [int(p) for p in _VERSION_PART.findall(version)]
    return tuple(parts) if parts else (0,)


@dataclass(frozen=True, slots=True)
class SkippedDocument:
    meta: DocumentMeta
    reason: str


def resolve_latest(
    documents: list[DocumentMeta],
) -> tuple[list[DocumentMeta], list[SkippedDocument]]:
    """
    Keep one DocumentMeta per doc_id — the highest version.
    When versions tie, keep the newer date.
    """
    by_id: dict[str, list[DocumentMeta]] = {}
    for doc in documents:
        by_id.setdefault(doc.doc_id, []).append(doc)

    kept: list[DocumentMeta] = []
    skipped: list[SkippedDocument] = []

    for doc_id, group in sorted(by_id.items()):
        if len(group) == 1:
            kept.append(group[0])
            continue

        winner = max(
            group,
            key=lambda d: (version_key(d.version), d.date, d.source_path.name),
        )
        kept.append(winner)
        for doc in group:
            if doc is winner:
                continue
            reason = (
                f"Older version {doc.version} of doc_id {doc_id!r} "
                f"(kept {winner.version} from {winner.source_path.name})"
            )
            skipped.append(SkippedDocument(meta=doc, reason=reason))

    kept.sort(key=lambda d: d.doc_id)
    skipped.sort(key=lambda s: s.meta.source_path.name)
    return kept, skipped