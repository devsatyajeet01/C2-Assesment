"""Contracts for embedding, chat, and reranking clients."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True, slots=True)
class RankedPassage:
    """One candidate passage after reranking."""

    index: int
    score: float
    text: str


@runtime_checkable
class Embedder(Protocol):
    """Turns text into dense vectors."""

    @property
    def embedding_dimensions(self) -> int: ...

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple document strings (batch-friendly)."""
        ...

    def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""
        ...


@runtime_checkable
class ChatLLM(Protocol):
    """Chat completion used by the agent."""

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        """Return assistant text; when json_schema is set, return JSON string."""
        ...


@runtime_checkable
class Reranker(Protocol):
    """Scores query–passage pairs for second-stage retrieval."""

    def rerank(self, query: str, passages: list[str]) -> list[RankedPassage]:
        """Return passages sorted by descending relevance score."""
        ...