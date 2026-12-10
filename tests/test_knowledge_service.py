from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.auth.principal import Principal
from app.clients.fakes import FakeEmbedder, FakeReranker
from app.config import Settings, clear_settings_cache
from app.core.audit import AuditLogger
from app.core.constants import NOT_FOUND_MESSAGE
from app.core.knowledge_service import KnowledgeService, NotFoundResult, SearchResult
from app.core.vector_store import VectorStore
from app.ingest.indexer import build_index

ALL_DOC_IDS = {
    "all-code-of-conduct",
    "all-employee-handbook",
    "all-incident-runbook",
    "all-it-security-handbook",
    "all-office-holiday-list",
}


@pytest.fixture
def knowledge_stack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    audit_path = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AUDIT_LOG_PATH", str(audit_path))
    clear_settings_cache()
    settings = Settings.from_env()
    embedder = FakeEmbedder(dimensions=16)
    build_index(embedder, settings=settings)
    audit = AuditLogger(path=audit_path)
    service = KnowledgeService(
        embedder=embedder,
        reranker=FakeReranker(),
        store=VectorStore(settings=settings),
        settings=settings,
        audit=audit,
    )
    yield service, audit, audit_path


def test_list_sources_counts_by_team(knowledge_stack) -> None:
    service, _, _ = knowledge_stack
    general = Principal("general_key", "general")
    finance = Principal("finance_key", "finance")
    hr = Principal("hr_key", "hr")

    general_ids = {s.doc_id for s in service.list_sources(general)}
    finance_ids = {s.doc_id for s in service.list_sources(finance)}
    hr_ids = {s.doc_id for s in service.list_sources(hr)}

    assert general_ids == ALL_DOC_IDS
    assert len(general_ids) == 5
    assert finance_ids == ALL_DOC_IDS | {
        "finance-audit-checklist",
        "finance-budget-approval",
        "finance-expense-policy",
    }
    assert len(finance_ids) == 8
    assert hr_ids == ALL_DOC_IDS | {
        "hr-disciplinary-process",
        "hr-leave-policy",
        "hr-salary-bands",
    }
    assert len(hr_ids) == 8
    assert "hr-leave-policy-v1" not in hr_ids


def test_finance_cross_team_search_is_generic_not_found(knowledge_stack) -> None:
    service, _, _ = knowledge_stack
    principal = Principal("finance_key", "finance")
    result = service.search_knowledge(principal, "salary bands")
    if isinstance(result, SearchResult):
        for hit in result.hits:
            assert hit.doc_id != "hr-salary-bands"
            assert "130,000" not in hit.text
            assert "Band Structure" not in hit.title
    else:
        assert isinstance(result, NotFoundResult)
        assert result.message == NOT_FOUND_MESSAGE


def test_get_document_section_same_not_found_for_hr_doc_and_fake(
    knowledge_stack,
) -> None:
    service, _, _ = knowledge_stack
    principal = Principal("finance_key", "finance")
    blocked = service.get_document_section(principal, "hr-salary-bands", "band-structure")
    fake = service.get_document_section(principal, "no-such-document", "anything")
    assert isinstance(blocked, NotFoundResult)
    assert isinstance(fake, NotFoundResult)
    assert blocked.message == fake.message == NOT_FOUND_MESSAGE


def test_hr_can_load_salary_band_section(knowledge_stack) -> None:
    service, _, _ = knowledge_stack
    principal = Principal("hr_key", "hr")
    hit = service.get_document_section(principal, "hr-salary-bands", "band-structure")
    assert not isinstance(hit, NotFoundResult)
    assert hit.doc_id == "hr-salary-bands"
    assert "130,000" in hit.text


def test_search_knowledge_batch_dedupes_and_returns_per_query(knowledge_stack) -> None:
    service, _, _ = knowledge_stack
    principal = Principal("finance_key", "finance")
    results = service.search_knowledge_batch(
        principal,
        ["meal allowance", "meal allowance", "  ", "travel policy"],
    )
    assert len(results) == 2
    assert all(isinstance(r, (SearchResult, NotFoundResult)) for r in results)


def test_audit_log_one_entry_per_call_without_secrets(knowledge_stack) -> None:
    service, audit, audit_path = knowledge_stack
    principal = Principal("finance_key", "finance")
    long_key_like = "x" * 40
    service.search_knowledge(principal, f"travel meal {long_key_like}")
    service.list_sources(principal)
    audit.close()
    lines = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) >= 2
    tools = {entry["tool"] for entry in lines}
    assert "search_knowledge" in tools
    assert "list_sources" in tools
    blob = audit_path.read_text(encoding="utf-8")
    assert long_key_like not in blob
    assert "[REDACTED]" in blob