from __future__ import annotations

from pathlib import Path

import pytest
from app.clients.fakes import FakeEmbedder, FakeReranker
from app.config import Settings, clear_settings_cache
from app.core.retrieval import retrieve_and_rerank
from app.core.vector_store import VectorStore
from app.ingest.indexer import build_index


@pytest.fixture
def indexed_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    clear_settings_cache()
    settings = Settings.from_env()
    embedder = FakeEmbedder(dimensions=16)
    stats1, _ = build_index(embedder, settings=settings)
    stats2, _ = build_index(embedder, settings=settings)
    store = VectorStore(settings=settings)
    return store, stats1, stats2


def test_team_filter_excludes_hr_for_finance(indexed_store) -> None:
    store, _, _ = indexed_store
    embedder = FakeEmbedder(dimensions=16)
    query_vec = embedder.embed_query("salary band compensation")
    finance_hits = store.query_for_team("finance", query_vec, n_results=50)
    assert finance_hits
    assert all(hit.team in {"finance", "all"} for hit in finance_hits)
    assert all(hit.doc_id != "hr-salary-bands" for hit in finance_hits)


def test_hr_sees_hr_and_all(indexed_store) -> None:
    store, _, _ = indexed_store
    embedder = FakeEmbedder(dimensions=16)
    query_vec = embedder.embed_query("annual leave days")
    hr_hits = store.query_for_team("hr", query_vec, n_results=20)
    teams = {h.team for h in hr_hits}
    assert "hr" in teams or any(h.doc_id == "hr-leave-policy" for h in hr_hits)


def test_reranker_only_sees_filtered_candidates(indexed_store) -> None:
    store, _, _ = indexed_store
    embedder = FakeEmbedder(dimensions=16)

    class SpyReranker(FakeReranker):
        def __init__(self) -> None:
            super().__init__()
            self.last_passages: list[str] = []

        def rerank(self, query: str, passages: list[str]):
            self.last_passages = list(passages)
            return super().rerank(query, passages)

    spy = SpyReranker()
    results = retrieve_and_rerank(
        "finance",
        "meal allowance international travel",
        embedder=embedder,
        reranker=spy,
        store=store,
    )
    assert spy.last_passages
    assert all("hr-salary-bands" not in p for p in spy.last_passages)
    if results:
        assert all(r.team in {"finance", "all"} for r in results)


def test_second_index_run_uses_cache_not_embedder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    clear_settings_cache()
    settings = Settings.from_env()
    embedder = FakeEmbedder(dimensions=16)
    stats1, _ = build_index(embedder, settings=settings)
    stats2, _ = build_index(embedder, settings=settings)
    assert stats1.embeddings_computed > 0
    assert stats2.embeddings_computed == 0
    assert stats2.embeddings_from_cache >= 0


def test_leave_policy_in_top_hits_for_hr(indexed_store) -> None:
    store, _, _ = indexed_store
    embedder = FakeEmbedder(dimensions=16)
    hits = retrieve_and_rerank(
        "hr",
        "How many days of annual leave do employees get?",
        embedder=embedder,
        reranker=FakeReranker(),
        store=store,
    )
    doc_ids = {h.doc_id for h in hits}
    assert "hr-leave-policy" in doc_ids or any("24" in h.content for h in hits)