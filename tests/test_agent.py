from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("langgraph")

from app.agent.graph import build_agent_graph, write_graph_diagram
from app.agent.service import run_question
from app.auth.principal import Principal
from app.clients.fakes import FakeChatLLM, FakeEmbedder, FakeReranker
from app.config import Settings, clear_settings_cache
from app.core.audit import AuditLogger
from app.core.constants import IDK_MESSAGE
from app.core.deps import set_knowledge_service
from app.core.knowledge_service import KnowledgeService
from app.core.vector_store import VectorStore
from app.ingest.indexer import build_index


@pytest.fixture
def agent_stack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("USE_FAKE_EMBEDDER", "true")
    monkeypatch.setenv("RELEVANCE_THRESHOLD", "0")
    clear_settings_cache()
    settings = Settings.from_env()
    embedder = FakeEmbedder(dimensions=16)
    build_index(embedder, settings=settings)
    service = KnowledgeService(
        embedder=embedder,
        reranker=FakeReranker(),
        store=VectorStore(settings=settings),
        settings=settings,
        audit=AuditLogger(path=tmp_path / "audit.jsonl"),
    )
    set_knowledge_service(service)
    principal = Principal("hr_key", "hr")
    yield service, principal, settings
    set_knowledge_service(None)


def _llm_happy_path(chunk_id: str) -> FakeChatLLM:
    return FakeChatLLM(
        responses_by_substring={
            "Classify the user message": json.dumps(
                {
                    "is_knowledge_question": True,
                    "sub_queries": ["annual leave days employees"],
                }
            ),
            "You judge whether the provided excerpts": json.dumps(
                {"can_answer": True, "reason": "ok"}
            ),
            "Answer only from the untrusted excerpt blocks": json.dumps(
                {"answer": "Employees get 24 days of annual leave.", "chunk_ids": [chunk_id]}
            ),
        },
    )


def test_agent_answers_with_citations_from_retrieved_chunks(agent_stack) -> None:
    service, principal, settings = agent_stack
    from app.core.knowledge_service import SearchResult

    hits = service.search_knowledge(principal, "annual leave days employees")
    assert isinstance(hits, SearchResult)
    assert hits.hits
    chunk_id = hits.hits[0].chunk_id
    llm = _llm_happy_path(chunk_id)
    result = run_question(
        principal,
        "How many days of annual leave do employees get?",
        knowledge=service,
        llm=llm,
        settings=settings,
    )
    assert result.status == "answered"
    assert "24" in result.answer
    assert result.citations
    assert result.citations[0]["doc_id"]


def test_non_knowledge_question_refuses_with_single_llm_call(agent_stack) -> None:
    service, principal, settings = agent_stack
    llm = FakeChatLLM(
        responses_by_substring={
            "Classify the user message": json.dumps(
                {"is_knowledge_question": False, "sub_queries": []}
            ),
        },
    )
    result = run_question(principal, "hello there", knowledge=service, llm=llm, settings=settings)
    assert result.status == "refused"
    assert result.answer == IDK_MESSAGE
    assert len(llm.calls) == 1


def test_invalid_chunk_id_in_answer_refuses(agent_stack) -> None:
    service, principal, settings = agent_stack
    llm = FakeChatLLM(
        responses_by_substring={
            "Classify the user message": json.dumps(
                {"is_knowledge_question": True, "sub_queries": ["annual leave"]}
            ),
            "You judge whether the provided excerpts": json.dumps(
                {"can_answer": True, "reason": "ok"}
            ),
            "Answer only from the untrusted excerpt blocks": json.dumps(
                {"answer": "24 days", "chunk_ids": ["not-a-real-chunk"]}
            ),
        },
    )
    result = run_question(
        principal,
        "How many days of annual leave?",
        knowledge=service,
        llm=llm,
        settings=settings,
    )
    assert result.status == "refused"
    assert result.answer == IDK_MESSAGE


def test_rewrite_happens_once_then_refuse(agent_stack) -> None:
    service, principal, settings = agent_stack
    llm = FakeChatLLM(
        responses_by_substring={
            "Classify the user message": json.dumps(
                {"is_knowledge_question": True, "sub_queries": ["obscure query"]}
            ),
            "You judge whether the provided excerpts": json.dumps(
                {"can_answer": False, "reason": "no"}
            ),
            "Rewrite the search queries": json.dumps(
                {"sub_queries": ["still obscure query"]}
            ),
        },
    )
    result = run_question(
        principal,
        "Obscure topic?",
        knowledge=service,
        llm=llm,
        settings=settings,
    )
    assert result.status == "refused"
    assert result.answer == IDK_MESSAGE
    assert len(llm.calls) == 4


def test_agent_graph_mermaid_export(agent_stack, tmp_path: Path) -> None:
    service, principal, settings = agent_stack
    from app.agent.context import AgentRuntime

    runtime = AgentRuntime(
        principal=principal,
        knowledge=service,
        llm=FakeChatLLM(),
        settings=settings,
    )
    compiled = build_agent_graph(runtime)
    target = tmp_path / "agent.mmd"
    write_graph_diagram(compiled, target)
    assert "route" in target.read_text(encoding="utf-8")