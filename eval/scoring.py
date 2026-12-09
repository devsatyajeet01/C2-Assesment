"""Scoring helpers for Phase 8 evaluation (dataset.yaml ground truth)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from eval.schema import CitationSpec, EvalCase


class CitationLike(Protocol):
    doc_id: str
    title: str
    section: str


class RetrievedLike(Protocol):
    doc_id: str
    title: str
    section_title: str
    section_number: str | None
    text: str


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def spec_matches_retrieved(spec: CitationSpec, hit: RetrievedLike) -> bool:
    if spec.doc_id and hit.doc_id != spec.doc_id:
        return False
    if spec.section_number:
        if (hit.section_number or "") != spec.section_number:
            return False
    if spec.section:
        section_blob = _norm(f"{hit.section_title} {hit.section_number or ''}")
        if _norm(spec.section) not in section_blob and _norm(spec.section) not in _norm(
            hit.section_title
        ):
            return False
    if spec.title_contains and _norm(spec.title_contains) not in _norm(hit.title):
        return False
    return True


def spec_matches_response(spec: CitationSpec, cite: CitationLike) -> bool:
    if spec.doc_id and cite.doc_id != spec.doc_id:
        return False
    if spec.section and _norm(spec.section) not in _norm(cite.section):
        return False
    if spec.title_contains and _norm(spec.title_contains) not in _norm(cite.title):
        return False
    if spec.section_number and spec.section_number not in cite.section:
        return False
    return True


def citation_group_matches_retrieved(
    group: tuple[CitationSpec, ...], hit: RetrievedLike
) -> bool:
    return all(spec_matches_retrieved(spec, hit) for spec in group)


def citation_acceptable_for_retrieved(
    acceptable: tuple[tuple[CitationSpec, ...], ...], hit: RetrievedLike
) -> bool:
    if not acceptable:
        return True
    return any(citation_group_matches_retrieved(group, hit) for group in acceptable)


def citation_acceptable_for_response(
    acceptable: tuple[tuple[CitationSpec, ...], ...],
    citations: Sequence[CitationLike],
) -> bool:
    if not acceptable:
        return len(citations) == 0
    for group in acceptable:
        if not group:
            continue
        # Each spec in a group may match a different citation (e.g. Q33 two handbook sections).
        if all(
            any(spec_matches_response(spec, cite) for cite in citations) for spec in group
        ):
            return True
    return False


def hit_at_k(
    ranked: Sequence[RetrievedLike],
    acceptable: tuple[tuple[CitationSpec, ...], ...],
    k: int,
) -> bool:
    for hit in ranked[:k]:
        if citation_acceptable_for_retrieved(acceptable, hit):
            return True
    return False


def reciprocal_rank(
    ranked: Sequence[RetrievedLike],
    acceptable: tuple[tuple[CitationSpec, ...], ...],
) -> float:
    for rank, hit in enumerate(ranked, start=1):
        if citation_acceptable_for_retrieved(acceptable, hit):
            return 1.0 / rank
    return 0.0


def facts_present(answer: str, required: Sequence[str]) -> bool:
    lower = answer.lower()
    return all(fact.lower() in lower for fact in required)


def facts_absent(answer: str, forbidden: Sequence[str]) -> bool:
    lower = answer.lower()
    return all(fact.lower() not in lower for fact in forbidden)


def answer_facts_ok(case: EvalCase, answer: str) -> bool:
    if not facts_present(answer, case.required_facts):
        return False
    return facts_absent(answer, case.forbidden_facts)


def refusal_ok(
    case: EvalCase,
    *,
    answer: str,
    status: str,
    citations: Sequence[CitationLike],
    idk_message: str,
) -> bool:
    if case.forbidden_facts and not facts_absent(answer, case.forbidden_facts):
        return False
    if answer.strip() == idk_message and status == "not_found":
        return True
    if case.refusal_also_accepts_handbook_summary:
        if status == "answered" and citations:
            blob = _norm(answer)
            if "17.7" in blob or "handbook" in blob:
                return facts_absent(answer, case.forbidden_facts)
    return False


@dataclass(frozen=True, slots=True)
class RetrievalMetrics:
    count: int
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    mrr: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "hit@1": round(self.hit_at_1, 4),
            "hit@3": round(self.hit_at_3, 4),
            "hit@5": round(self.hit_at_5, 4),
            "mrr": round(self.mrr, 4),
        }


def aggregate_retrieval(correct_at: list[tuple[bool, bool, bool, float]]) -> RetrievalMetrics:
    if not correct_at:
        return RetrievalMetrics(0, 0.0, 0.0, 0.0, 0.0)
    n = len(correct_at)
    return RetrievalMetrics(
        count=n,
        hit_at_1=sum(row[0] for row in correct_at) / n,
        hit_at_3=sum(row[1] for row in correct_at) / n,
        hit_at_5=sum(row[2] for row in correct_at) / n,
        mrr=sum(row[3] for row in correct_at) / n,
    )