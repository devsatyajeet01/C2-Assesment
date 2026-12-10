"""High-level agent entry (used by POST /ask in Phase 6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.agent.context import AgentRuntime
from app.agent.graph import build_agent_graph
from app.agent.state import AgentState, Citation
from app.auth.principal import Principal
from app.clients.protocols import ChatLLM
from app.config import Settings, get_settings
from app.core.constants import IDK_MESSAGE
from app.core.deps import get_knowledge_service
from app.core.knowledge_service import KnowledgeService


@dataclass(frozen=True, slots=True)
class AgentAnswer:
    status: Literal["answered", "refused"]
    answer: str
    citations: list[Citation]
    llm_calls: int
    ask_phases: dict[str, float] | None = None


def run_question(
    principal: Principal,
    question: str,
    *,
    knowledge: KnowledgeService | None = None,
    llm: ChatLLM | None = None,
    settings: Settings | None = None,
) -> AgentAnswer:
    settings = settings or get_settings()
    knowledge = knowledge or get_knowledge_service()
    if llm is None:
        raise ValueError("llm is required for run_question")
    runtime = AgentRuntime(
        principal=principal,
        knowledge=knowledge,
        llm=llm,
        settings=settings,
    )
    graph = build_agent_graph(runtime)
    initial: AgentState = {
        "question": question.strip(),
        "rewrite_count": 0,
        "llm_calls": 0,
        "retrieved": [],
    }
    final = graph.invoke(initial)
    status = final.get("status", "refused")
    answer = final.get("answer", IDK_MESSAGE)
    citations = final.get("citations", [])
    phases = final.get("phase_timings") or None
    if status != "answered":
        return AgentAnswer(
            status="refused",
            answer=IDK_MESSAGE,
            citations=[],
            llm_calls=final.get("llm_calls", 0),
            ask_phases=phases,
        )
    return AgentAnswer(
        status="answered",
        answer=answer,
        citations=citations,
        llm_calls=final.get("llm_calls", 0),
        ask_phases=phases,
    )