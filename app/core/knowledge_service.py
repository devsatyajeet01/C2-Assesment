"""Team-scoped knowledge operations (no team parameter from clients)."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date

from app.auth.principal import Principal
from app.clients.protocols import Embedder, Reranker
from app.config import Settings, get_settings
from app.core.audit import AuditLogger
from app.core.constants import NOT_FOUND_MESSAGE
from app.core.models import RetrievedChunk
from app.core.retrieval import retrieve_and_rerank, retrieve_and_rerank_with_vector
from app.core.vector_store import VectorStore
from app.ingest.chunking import slugify
from app.models import Team

_DOC_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SECTION_PATTERN = re.compile(r"^[a-zA-Z0-9._\s-]{1,120}$")


@dataclass(frozen=True, slots=True)
class SourceDocument:
    doc_id: str
    title: str
    team: Team
    version: str
    date: date


@dataclass(frozen=True, slots=True)
class KnowledgeHit:
    chunk_id: str
    doc_id: str
    title: str
    section_title: str
    section_number: str | None
    version: str
    date: date
    text: str
    citation: str
    rerank_score: float | None = None

    @staticmethod
    def from_chunk(chunk: RetrievedChunk) -> KnowledgeHit:
        section_label = (
            f"{chunk.section_number} {chunk.section_title}"
            if chunk.section_number
            else chunk.section_title
        )
        citation = f"{chunk.title}, {section_label} (v{chunk.version})"
        return KnowledgeHit(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            title=chunk.title,
            section_title=chunk.section_title,
            section_number=chunk.section_number,
            version=chunk.version,
            date=chunk.date,
            text=chunk.content,
            citation=citation,
            rerank_score=chunk.rerank_score,
        )


@dataclass(frozen=True, slots=True)
class NotFoundResult:
    message: str = NOT_FOUND_MESSAGE


@dataclass(frozen=True, slots=True)
class SearchResult:
    hits: list[KnowledgeHit]


class KnowledgeService:
    def __init__(
        self,
        *,
        embedder: Embedder,
        reranker: Reranker,
        store: VectorStore | None = None,
        settings: Settings | None = None,
        audit: AuditLogger | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._embedder = embedder
        self._reranker = reranker
        self._store = store or VectorStore(settings=self._settings)
        self._audit = audit or AuditLogger()

    def warmup_embedder(self) -> None:
        self._embedder.embed_query("warmup")

    @staticmethod
    def _dedupe_queries(queries: list[str]) -> list[str]:
        seen: set[str] = set()
        unique: list[str] = []
        for raw in queries:
            q = raw.strip()
            if not q:
                continue
            key = q.lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(q)
        return unique

    def _search_one_vector(
        self,
        principal: Principal,
        query: str,
        query_vector: list[float],
        *,
        top_k: int | None,
    ) -> SearchResult | NotFoundResult:
        start = time.perf_counter()
        chunks = retrieve_and_rerank_with_vector(
            principal.team,
            query,
            query_vector,
            reranker=self._reranker,
            store=self._store,
            settings=self._settings,
            rerank_top_n=top_k,
        )
        if not chunks:
            self._audit.log(
                tool="search_knowledge",
                outcome="not_found",
                key_id=principal.key_id,
                team=principal.team,
                query=query,
                result_count=0,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            return NotFoundResult()

        limit = top_k if top_k is not None else self._settings.rerank_top_n
        hits = [KnowledgeHit.from_chunk(c) for c in chunks[:limit]]
        self._audit.log(
            tool="search_knowledge",
            outcome="ok",
            key_id=principal.key_id,
            team=principal.team,
            query=query,
            result_count=len(hits),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        return SearchResult(hits=hits)

    def search_knowledge_batch(
        self,
        principal: Principal,
        queries: list[str],
        *,
        top_k: int | None = None,
    ) -> list[SearchResult | NotFoundResult]:
        unique = self._dedupe_queries(queries)
        if not unique:
            return []

        vectors = self._embedder.embed_texts(unique)
        results: list[SearchResult | NotFoundResult] = [NotFoundResult()] * len(unique)
        with ThreadPoolExecutor(max_workers=min(3, len(unique))) as pool:
            futures = {
                pool.submit(
                    self._search_one_vector,
                    principal,
                    query,
                    vector,
                    top_k=top_k,
                ): index
                for index, (query, vector) in enumerate(zip(unique, vectors, strict=True))
            }
            for future in as_completed(futures):
                index = futures[future]
                results[index] = future.result()
        return results

    def search_knowledge(
        self,
        principal: Principal,
        query: str,
        *,
        top_k: int | None = None,
    ) -> SearchResult | NotFoundResult:
        start = time.perf_counter()
        query = query.strip()
        if not query:
            self._audit.log(
                tool="search_knowledge",
                outcome="not_found",
                key_id=principal.key_id,
                team=principal.team,
                query=query,
                result_count=0,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            return NotFoundResult()

        chunks = retrieve_and_rerank(
            principal.team,
            query,
            embedder=self._embedder,
            reranker=self._reranker,
            store=self._store,
            settings=self._settings,
            rerank_top_n=top_k,
        )

        if not chunks:
            self._audit.log(
                tool="search_knowledge",
                outcome="not_found",
                key_id=principal.key_id,
                team=principal.team,
                query=query,
                result_count=0,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            return NotFoundResult()

        limit = top_k if top_k is not None else self._settings.rerank_top_n
        hits = [KnowledgeHit.from_chunk(c) for c in chunks[:limit]]
        self._audit.log(
            tool="search_knowledge",
            outcome="ok",
            key_id=principal.key_id,
            team=principal.team,
            query=query,
            result_count=len(hits),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        return SearchResult(hits=hits)

    def _section_matches(self, section_title: str, section_number: str, section: str) -> bool:
        normalized = section.strip().lower()
        if section_number and section_number.lower() == normalized:
            return True
        if slugify(section_title) == slugify(section):
            return True
        if normalized == section_title.strip().lower():
            return True
        return False

    def get_document_section(
        self,
        principal: Principal,
        doc_id: str,
        section: str,
    ) -> KnowledgeHit | NotFoundResult:
        start = time.perf_counter()
        doc_id = doc_id.strip().lower()
        section = section.strip()

        if not _DOC_ID_PATTERN.fullmatch(doc_id) or not _SECTION_PATTERN.fullmatch(section):
            self._record_section(principal, doc_id, section, start, not_found=True)
            return NotFoundResult()

        metadatas = self._store.list_metadatas_for_team(principal.team)
        matching: list[dict] = []
        for meta in metadatas:
            if meta.get("doc_id") != doc_id:
                continue
            section_number = meta.get("section_number") or ""
            section_title = meta.get("section_title") or ""
            if self._section_matches(section_title, section_number, section):
                matching.append(meta)

        if not matching:
            self._record_section(principal, doc_id, section, start, not_found=True)
            return NotFoundResult()

        chunk_id = matching[0]["chunk_id"]
        chunk = self._store.get_chunk(chunk_id)
        if chunk is None:
            self._record_section(principal, doc_id, section, start, not_found=True)
            return NotFoundResult()
        hit = KnowledgeHit.from_chunk(chunk)
        self._record_section(principal, doc_id, section, start, not_found=False, result_count=1)
        return hit

    def _record_section(
        self,
        principal: Principal,
        doc_id: str,
        section: str,
        start: float,
        *,
        not_found: bool,
        result_count: int = 0,
    ) -> None:
        self._audit.log(
            tool="get_document_section",
            outcome="not_found" if not_found else "ok",
            key_id=principal.key_id,
            team=principal.team,
            query=f"{doc_id}/{section}",
            result_count=result_count,
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    def list_sources(self, principal: Principal) -> list[SourceDocument]:
        start = time.perf_counter()
        seen: dict[str, SourceDocument] = {}
        for meta in self._store.list_metadatas_for_team(principal.team):
            doc_id = meta["doc_id"]
            if doc_id in seen:
                continue
            seen[doc_id] = SourceDocument(
                doc_id=doc_id,
                title=meta["title"],
                team=meta["team"],  # type: ignore[arg-type]
                version=meta["version"],
                date=date.fromisoformat(meta["date"]),
            )
        sources = sorted(seen.values(), key=lambda item: item.title.lower())
        self._audit.log(
            tool="list_sources",
            outcome="ok",
            key_id=principal.key_id,
            team=principal.team,
            result_count=len(sources),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        return sources