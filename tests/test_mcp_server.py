from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from app.api.app import create_app
from app.auth.keys import build_registry_entries, generate_api_key, save_registry
from app.clients.fakes import FakeEmbedder, FakeReranker
from app.config import Settings, clear_settings_cache
from app.core.audit import AuditLogger
from app.core.deps import set_knowledge_service
from app.core.knowledge_service import KnowledgeService
from app.core.vector_store import VectorStore
from app.ingest.indexer import build_index
from app.mcp_server.server import mcp
from fastapi.testclient import TestClient


@pytest.fixture
def mcp_http_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pepper = "test-pepper-" + "p" * 16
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
    client = TestClient(create_app())
    yield client, finance, revoked, audit_path
    set_knowledge_service(None)
    client.close()


def test_mcp_lists_exactly_three_tools_without_team_params() -> None:
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert names == {"search_knowledge", "get_document_section", "list_sources"}
    for tool in tools:
        schema = tool.inputSchema
        props = schema.get("properties", {})
        assert "team" not in props
        assert "user" not in props


def test_mcp_http_returns_401_without_valid_key(mcp_http_client) -> None:
    client, _, revoked, audit_path = mcp_http_client
    assert client.post("/mcp", json={}).status_code == 401
    assert (
        client.post("/mcp", json={}, headers={"X-API-Key": "not-a-valid-key"}).status_code == 401
    )
    assert client.post("/mcp", json={}, headers={"X-API-Key": revoked}).status_code == 401

    lines = audit_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines
    unauthorized = [
        json.loads(line) for line in lines if json.loads(line)["outcome"] == "unauthorized"
    ]
    assert len(unauthorized) >= 3
    assert all(entry.get("tool") == "mcp" for entry in unauthorized)
    assert all(entry.get("team") is None for entry in unauthorized)


def test_mcp_http_allows_valid_key_past_auth(mcp_http_client) -> None:
    client, finance, _, _ = mcp_http_client
    response = client.post(
        "/mcp",
        headers={"X-API-Key": finance},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert response.status_code != 401