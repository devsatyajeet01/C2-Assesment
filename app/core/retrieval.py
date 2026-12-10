"""Retrieve and rerank chunks for a team (no team argument from callers beyond principal)."""

from __future__ import annotations

from app.clients.protocols import Embedder, Reranker
from app.config import Settings, get_settings
from app.core.models import RetrievedChunk
from app.core.vector_store import VectorStore
from app.models import Team


def _normalize_scores(scores: list[float]) -> list[float]:
    if not scores:
        return []
    low = min(scores)
    high = max(scores)
    if high == low:
        return [1.0 for _ in scores]
    return [(s - low) / (high - low) for s in scores]


def retrieve_and_rerank_with_vector(
    team: Team,
    query: str,
    query_vector: list[float],
    *,
    reranker: Reranker,
    store: VectorStore | None = None,
    settings: Settings | None = None,
    rerank_top_n: int | None = None,
) -> list[RetrievedChunk]:
    settings = settings or get_settings()
    store = store or VectorStore(settings=settings)

    candidates = store.query_for_team(
        team,
        query_vector,
        n_results=settings.rerank_candidate_count,
    )
    if not candidates:
        return []

    passages = [c.content for c in candidates]
    ranked = reranker.rerank(query, passages)
    limit = rerank_top_n if rerank_top_n is not None else settings.rerank_top_n
    top = ranked[:limit]
    norm_scores = _normalize_scores([item.score for item in top])

    results: list[RetrievedChunk] = []
    for item, norm in zip(top, norm_scores, strict=True):
        if norm < settings.relevance_threshold:
            continue
        base = candidates[item.index]
        results.append(
            RetrievedChunk(
                chunk_id=base.chunk_id,
                doc_id=base.doc_id,
                title=base.title,
                team=base.team,
                date=base.date,
                version=base.version,
                section_title=base.section_title,
                section_number=base.section_number,
                chapter=base.chapter,
                content=base.content,
                vector_score=base.vector_score,
                rerank_score=norm,
            )
        )
    return results


def retrieve_and_rerank(
    team: Team,
    query: str,
    *,
    embedder: Embedder,
    reranker: Reranker,
    store: VectorStore | None = None,
    settings: Settings | None = None,
    rerank_top_n: int | None = None,
) -> list[RetrievedChunk]:
    settings = settings or get_settings()
    store = store or VectorStore(settings=settings)

    query_vector = embedder.embed_query(query)
    return retrieve_and_rerank_with_vector(
        team,
        query,
        query_vector,
        reranker=reranker,
        store=store,
        settings=settings,
        rerank_top_n=rerank_top_n,
    )