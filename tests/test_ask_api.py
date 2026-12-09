from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from app.agent.service import AgentAnswer
from app.api.app import create_app
from app.api.deps import set_chat_llm
from app.auth.keys import build_registry_entries, generate_api_key, save_registry
from app.clients.fakes import FakeChatLLM, FakeEmbedder, FakeReranker
from app.config import Settings, clear_settings_cache
from app.core.audit import AuditLogger
from app.core.constants import IDK_MESSAGE
from app.core.deps import set_knowledge_service
from app.core.knowledge_service import KnowledgeService
from app.core.vector_store import VectorStore
from app.ingest.indexer import build_index
from fastapi.testclient import TestClient


@pytest.fixture
def ask_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pepper = "test-pepper-" + "a" * 16
    hr = generate_api_key()
    finance = generate_api_key()
    general = generate_api_key()
    revoked = generate_api_key()
    registry = tmp_path / "keys.json"
    save_registry(
        registry,
        build_registry_entries(
            pepper,
            hr_key=hr,
            finance_key=finance,
            general_key=general,
            revoked_key=revoked,
        ),
    )
    audit_path = tmp_path / "audit.jsonl"
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    monkeypatch.setenv("KEY_PEPPER", pepper)
    monkeypatch.setenv("KEYS_REGISTRY_PATH", str(registry))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(audit_path))
    monkeypatch.setenv("USE_FAKE_EMBEDDER", "true")
    monkeypatch.setenv("RELEVANCE_THRESHOLD", "0")
    monkeypatch.setenv("ASK_RATE_LIMIT_PER_MINUTE", "30")
    clear_settings_cache()
    settings = Settings.from_env()
    embedder = FakeEmbedder(dimensions=16)
    build_index(embedder, settings=settings)
    service = KnowledgeService(
        embedder=embedder,
        reranker=FakeReranker(),
        store=VectorStore(settings=settings),
        settings=settings,
        audit=AuditLogger(path=audit_path),
    )
    set_knowledge_service(service)
    set_chat_llm(FakeChatLLM())
    audit = AuditLogger(path=audit_path)
    client = TestClient(create_app(audit=audit))
    yield client, hr, finance, audit_path
    set_knowledge_service(None)
    set_chat_llm(None)
    client.close()


def test_health_returns_empty_object(ask_client) -> None:
    client, _, _, _ = ask_client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {}


def test_ask_requires_valid_key(ask_client) -> None:
    client, hr, _, audit_path = ask_client
    assert client.post("/ask", json={"question": "hello"}).status_code == 401
    assert (
        client.post(
            "/ask",
            json={"question": "hello"},
            headers={"X-API-Key": hr + "bad"},
        ).status_code
        == 401
    )
    lines = audit_path.read_text(encoding="utf-8").splitlines()
    assert any(json.loads(line)["outcome"] == "unauthorized" for line in lines if line)


def test_ask_rejects_extra_fields(ask_client) -> None:
    client, hr, _, _ = ask_client
    response = client.post(
        "/ask",
        json={"question": "leave days", "team": "hr"},
        headers={"X-API-Key": hr},
    )
    assert response.status_code == 422


def test_ask_refusal_returns_not_found_status(ask_client) -> None:
    client, hr, _, _ = ask_client
    set_chat_llm(
        FakeChatLLM(
            fixed_response='{"is_knowledge_question": false, "sub_queries": []}',
        )
    )
    response = client.post(
        "/ask",
        json={"question": "hi"},
        headers={"X-API-Key": hr},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "not_found"
    assert body["answer"] == IDK_MESSAGE
    assert body["citations"] == []


def test_ask_rate_limit_returns_429(ask_client, monkeypatch: pytest.MonkeyPatch) -> None:
    client, hr, _, _ = ask_client
    from app.api.rate_limit import PerKeyRateLimiter

    client.app.state.rate_limiter = PerKeyRateLimiter(max_per_minute=1)
    headers = {"X-API-Key": hr}
    refused = AgentAnswer(status="refused", answer=IDK_MESSAGE, citations=[], llm_calls=0)
    with patch("app.api.routes.run_question", return_value=refused):
        assert client.post("/ask", json={"question": "one"}, headers=headers).status_code == 200
        assert client.post("/ask", json={"question": "two"}, headers=headers).status_code == 429


def test_ask_service_failure_returns_503(ask_client) -> None:
    client, hr, _, audit_path = ask_client
    with patch("app.api.routes.run_question", side_effect=RuntimeError("boom")):
        response = client.post(
            "/ask",
            json={"question": "leave"},
            headers={"X-API-Key": hr},
        )
    assert response.status_code == 503
    assert response.json()["detail"] == "Service temporarily unavailable"
    assert any(
        json.loads(line)["outcome"] == "error"
        for line in audit_path.read_text(encoding="utf-8").splitlines()
        if line
    )


def test_chat_page_loads(ask_client) -> None:
    client, _, _, _ = ask_client
    response = client.get("/")
    assert response.status_code == 200
    assert "Secure Knowledge Assistant" in response.text
    assert "localStorage" not in response.text


def test_ask_answered_with_citations(ask_client) -> None:
    client, hr, _, _ = ask_client
    set_chat_llm(
        FakeChatLLM(
            responses_by_substring={
                "Classify the user message": (
                    '{"is_knowledge_question": true, "sub_queries": ["annual leave"]}'
                ),
                "You judge whether the provided excerpts": '{"can_answer": true, "reason": "ok"}',
                "Answer only from the untrusted excerpt blocks": (
                    '{"answer": "24 days", "chunk_ids": ["hr-leave-policy#annual-leave"]}'
                ),
            },
        )
    )
    with patch(
        "app.api.routes.run_question",
        return_value=AgentAnswer(
            status="answered",
            answer="24 days",
            citations=[
                {
                    "doc_id": "hr-leave-policy",
                    "title": "Leave",
                    "section": "Annual Leave",
                    "version": "2.0",
                    "date": "2026-01-01",
                }
            ],
            llm_calls=3,
        ),
    ):
        response = client.post(
            "/ask",
            json={"question": "How many leave days?"},
            headers={"X-API-Key": hr},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "answered"
    assert data["citations"][0]["doc_id"] == "hr-leave-policy"