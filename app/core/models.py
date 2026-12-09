"""Core retrieval types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.models import Team


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    title: str
    team: Team
    date: date
    version: str
    section_title: str
    section_number: str | None
    chapter: str | None
    content: str
    vector_score: float
    rerank_score: float | None = None