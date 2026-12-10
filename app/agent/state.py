"""LangGraph agent state (no team field — ACL is enforced in retrieval only)."""

from __future__ import annotations

from typing import Literal, TypedDict

from app.core.knowledge_service import KnowledgeHit


class Citation(TypedDict):
    doc_id: str
    title: str
    section: str
    version: str
    date: str


class AgentState(TypedDict, total=False):
    question: str
    sub_queries: list[str]
    rewrite_count: int
    retrieved: list[KnowledgeHit]
    grade_passed: bool
    answer: str
    citations: list[Citation]
    status: Literal["answered", "refused"]
    llm_calls: int
    phase_timings: dict[str, float]
    sub_query_count: int


def chunk_map(hits: list[KnowledgeHit]) -> dict[str, KnowledgeHit]:
    return {hit.chunk_id: hit for hit in hits}