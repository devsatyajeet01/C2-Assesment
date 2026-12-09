"""Deterministic stand-ins for offline tests (no API keys or model weights)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from app.clients.protocols import ChatMessage, RankedPassage


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _hash_vector(text: str, dimensions: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    for i in range(dimensions):
        byte = digest[i % len(digest)]
        values.append((byte / 127.5) - 1.0)
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


class FakeEmbedder:
    """Same input text always yields the same unit-scale vector."""

    def __init__(self, dimensions: int = 16) -> None:
        self._dimensions = dimensions

    @property
    def embedding_dimensions(self) -> int:
        return self._dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [_hash_vector(t, self._dimensions) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return _hash_vector(query, self._dimensions)


class FakeReranker:
    """Scores by token overlap between query and passage (deterministic)."""

    def rerank(self, query: str, passages: list[str]) -> list[RankedPassage]:
        q_tokens = _tokenize(query)
        ranked: list[RankedPassage] = []
        for index, text in enumerate(passages):
            p_tokens = _tokenize(text)
            if not q_tokens:
                score = 0.0
            else:
                score = len(q_tokens & p_tokens) / len(q_tokens)
            ranked.append(RankedPassage(index=index, score=score, text=text))
        ranked.sort(key=lambda item: (-item.score, item.index))
        return ranked


class FakeChatLLM:
    """Returns canned text via fixed_response, responses_by_substring, or responses_by_role."""

    def __init__(
        self,
        *,
        fixed_response: str = '{"decision": "answerable"}',
        responses_by_substring: dict[str, str] | None = None,
        responses_by_role: dict[str, str] | None = None,
    ) -> None:
        self.fixed_response = fixed_response
        self.responses_by_substring = responses_by_substring or {}
        self.responses_by_role = responses_by_role or {}
        self.calls: list[list[ChatMessage]] = []

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        del temperature, max_tokens, json_schema
        self.calls.append(list(messages))
        body = "\n".join(m.content for m in messages)
        for needle, response in self.responses_by_substring.items():
            if needle in body:
                return response
        for message in reversed(messages):
            if message.role in self.responses_by_role:
                return self.responses_by_role[message.role]
        return self.fixed_response

    def set_structured(self, payload: dict[str, Any]) -> None:
        """Convenience: set fixed_response to JSON."""
        self.fixed_response = json.dumps(payload)