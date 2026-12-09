"""Shared runtime service wiring (overridable in tests)."""

from __future__ import annotations

import os

from app.clients.fakes import FakeEmbedder, FakeReranker
from app.clients.local_reranker import LocalCrossEncoderReranker
from app.clients.openai_embedder import OpenAIEmbedder
from app.config import Settings, get_settings
from app.core.knowledge_service import KnowledgeService

_service: KnowledgeService | None = None


def _use_fake_embedder(settings: Settings) -> bool:
    flag = os.environ.get("USE_FAKE_EMBEDDER", "").strip().lower()
    return flag in {"1", "true", "yes"}


def create_knowledge_service(settings: Settings | None = None) -> KnowledgeService:
    settings = settings or get_settings()
    if _use_fake_embedder(settings):
        embedder = FakeEmbedder(dimensions=16)
        reranker = FakeReranker()
    else:
        embedder = OpenAIEmbedder(settings)
        reranker = LocalCrossEncoderReranker()
    return KnowledgeService(embedder=embedder, reranker=reranker, settings=settings)


def get_knowledge_service() -> KnowledgeService:
    global _service
    if _service is None:
        _service = create_knowledge_service()
    return _service


def set_knowledge_service(service: KnowledgeService | None) -> None:
    global _service
    _service = service