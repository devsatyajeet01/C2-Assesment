"""Shared domain types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

ChunkLevel = Literal["chapter", "subsection"]

Team = Literal["hr", "finance", "all"]
ALLOWED_TEAMS: frozenset[str] = frozenset({"hr", "finance", "all"})

FRONT_MATTER_FIELDS = (
    "title",
    "doc_id",
    "team",
    "date",
    "version",
    "status",
)


@dataclass(frozen=True, slots=True)
class DocumentMeta:
    """Metadata from a policy Markdown file's YAML front matter."""

    title: str
    doc_id: str
    team: Team
    date: date
    version: str
    status: str
    source_path: Path

    @property
    def is_superseded(self) -> bool:
        lowered = self.status.lower()
        return "superseded" in lowered


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """One searchable unit produced by ingestion."""

    chunk_id: str
    doc_id: str
    title: str
    team: Team
    date: date
    version: str
    section_title: str
    section_number: str | None
    chapter: str | None
    chunk_level: ChunkLevel
    content: str
    content_hash: str
    injection_sanitized: bool
    source_path: Path