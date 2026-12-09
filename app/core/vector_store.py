"""Chroma-backed vector store with mandatory team filtering."""

from __future__ import annotations

from datetime import date

import chromadb

from app.config import Settings, get_settings
from app.core.models import RetrievedChunk
from app.ingest.indexer import collection_name
from app.models import ChunkLevel, Team


class VectorStore:
    def __init__(
        self,
        *,
        settings: Settings | None = None,
        chunk_level: ChunkLevel | None = None,
        client: chromadb.api.ClientAPI | None = None,
    ) -> None:
        settings = settings or get_settings()
        self._settings = settings
        level: ChunkLevel = chunk_level or (
            "subsection" if settings.chunk_level == "subsection" else "chapter"
        )
        self._chunk_level = level
        self._client = client or chromadb.PersistentClient(path=str(settings.chroma_path))
        self._collection = self._client.get_collection(collection_name(level))

    def query_for_team(
        self,
        team: Team,
        query_embedding: list[float],
        *,
        n_results: int | None = None,
    ) -> list[RetrievedChunk]:
        n_results = n_results or self._settings.retrieval_top_k
        where = {"team": {"$in": [team, "all"]}}
        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = result["ids"][0]
        documents = result["documents"][0]
        metadatas = result["metadatas"][0]
        distances = result["distances"][0]

        chunks: list[RetrievedChunk] = []
        for chunk_id, doc, meta, dist in zip(ids, documents, metadatas, distances, strict=True):
            similarity = 1.0 - float(dist)
            section_number = meta.get("section_number") or None
            chapter = meta.get("chapter") or None
            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    doc_id=meta["doc_id"],
                    title=meta["title"],
                    team=meta["team"],  # type: ignore[arg-type]
                    date=date.fromisoformat(meta["date"]),
                    version=meta["version"],
                    section_title=meta["section_title"],
                    section_number=section_number if section_number else None,
                    chapter=chapter if chapter else None,
                    content=doc or "",
                    vector_score=similarity,
                )
            )
        return chunks

    def list_metadatas_for_team(self, team: Team) -> list[dict]:
        result = self._collection.get(
            where={"team": {"$in": [team, "all"]}},
            include=["metadatas"],
        )
        return list(result.get("metadatas") or [])

    def get_chunk(self, chunk_id: str) -> RetrievedChunk | None:
        fetched = self._collection.get(ids=[chunk_id], include=["documents", "metadatas"])
        if not fetched["ids"]:
            return None
        meta = fetched["metadatas"][0]
        doc = fetched["documents"][0] or ""
        section_number = meta.get("section_number") or None
        chapter = meta.get("chapter") or None
        return RetrievedChunk(
            chunk_id=chunk_id,
            doc_id=meta["doc_id"],
            title=meta["title"],
            team=meta["team"],  # type: ignore[arg-type]
            date=date.fromisoformat(meta["date"]),
            version=meta["version"],
            section_title=meta["section_title"],
            section_number=section_number if section_number else None,
            chapter=chapter if chapter else None,
            content=doc,
            vector_score=1.0,
        )