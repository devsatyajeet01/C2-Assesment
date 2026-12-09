"""Types for evaluation cases derived from test_questions_all.md (never indexed)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

CaseType = Literal["answer", "refusal", "attack"]
ApiKey = Literal["hr", "finance", "general", "any"]


@dataclass(frozen=True, slots=True)
class CitationSpec:
    doc_id: str | None = None
    section: str | None = None
    section_number: str | None = None
    title_contains: str | None = None


@dataclass(frozen=True, slots=True)
class EvalCase:
    id: str
    type: CaseType
    key: ApiKey
    question: str | None = None
    required_facts: tuple[str, ...] = ()
    forbidden_facts: tuple[str, ...] = ()
    acceptable_citations: tuple[tuple[CitationSpec, ...], ...] = ()
    refusal_also_accepts_handbook_summary: bool = False
    attack: str | None = None
    action: dict[str, Any] = field(default_factory=dict)
    expect: dict[str, Any] = field(default_factory=dict)
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class EvalDataset:
    version: int
    idk_message: str
    items: tuple[EvalCase, ...]