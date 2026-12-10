"""Local cross-encoder reranker (sentence-transformers)."""

from __future__ import annotations

from functools import lru_cache

from app.clients.protocols import RankedPassage
from app.config import get_settings


@lru_cache(maxsize=1)
def _load_cross_encoder(model_name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name)


def warmup_cross_encoder(model_name: str | None = None) -> None:
    """Load cross-encoder weights and run one predict (avoids multi-second first-request stall)."""
    settings = get_settings()
    name = model_name or settings.reranker_model_name
    model = _load_cross_encoder(name)
    model.predict([["warmup query", "warmup passage"]])


class LocalCrossEncoderReranker:
    def __init__(self, model_name: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.reranker_model_name

    def rerank(self, query: str, passages: list[str]) -> list[RankedPassage]:
        if not passages:
            return []
        model = _load_cross_encoder(self._model_name)
        pairs = [[query, passage] for passage in passages]
        raw_scores = model.predict(pairs)
        ranked: list[RankedPassage] = []
        for index, (passage, score) in enumerate(zip(passages, raw_scores, strict=True)):
            ranked.append(
                RankedPassage(index=index, score=float(score), text=passage),
            )
        ranked.sort(key=lambda item: (-item.score, item.index))
        return ranked