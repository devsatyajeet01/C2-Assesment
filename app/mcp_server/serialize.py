"""MCP tool response payloads."""

from __future__ import annotations

from typing import Any

from app.core.constants import NOT_FOUND_MESSAGE
from app.core.knowledge_service import KnowledgeHit, NotFoundResult, SearchResult, SourceDocument


def serialize_hit(hit: KnowledgeHit) -> dict[str, Any]:
    return {
        "chunk_id": hit.chunk_id,
        "doc_id": hit.doc_id,
        "title": hit.title,
        "section_title": hit.section_title,
        "section_number": hit.section_number,
        "version": hit.version,
        "date": hit.date.isoformat(),
        "text": hit.text,
        "citation": hit.citation,
    }


def serialize_source(source: SourceDocument) -> dict[str, Any]:
    return {
        "doc_id": source.doc_id,
        "title": source.title,
        "team": source.team,
        "version": source.version,
        "date": source.date.isoformat(),
    }


def serialize_search(result: SearchResult | NotFoundResult) -> dict[str, Any]:
    if isinstance(result, NotFoundResult):
        return {"status": "not_found", "message": result.message or NOT_FOUND_MESSAGE, "hits": []}
    return {
        "status": "ok",
        "hits": [serialize_hit(hit) for hit in result.hits],
    }


def serialize_section(result: KnowledgeHit | NotFoundResult) -> dict[str, Any]:
    if isinstance(result, NotFoundResult):
        return {"status": "not_found", "message": result.message or NOT_FOUND_MESSAGE}
    return {"status": "ok", **serialize_hit(result)}