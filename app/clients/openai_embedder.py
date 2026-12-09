"""OpenAI embedding client."""

from __future__ import annotations

import logging
import time

from openai import OpenAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class OpenAIEmbedder:
    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAIEmbedder")
        self._client = OpenAI(api_key=settings.openai_api_key, timeout=60.0)
        self._model = settings.embed_model
        self._batch_size = 64
        self.total_tokens = 0

    @property
    def embedding_dimensions(self) -> int:
        return 1536 if "3-small" in self._model else 1536

    def _embed_batch_with_retry(self, texts: list[str]) -> list[list[float]]:
        last_error: Exception | None = None
        for attempt in range(4):
            try:
                response = self._client.embeddings.create(model=self._model, input=texts)
                if response.usage:
                    self.total_tokens += response.usage.total_tokens
                return [list(item.embedding) for item in response.data]
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                delay = 0.5 * (2**attempt)
                logger.warning("Embedding batch failed (attempt %s): %s", attempt + 1, exc)
                time.sleep(delay)
        assert last_error is not None
        raise last_error

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(self._embed_batch_with_retry(batch))
        return vectors

    def embed_query(self, query: str) -> list[float]:
        return self._embed_batch_with_retry([query])[0]