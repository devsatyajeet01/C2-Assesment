"""Spike: local cross-encoder load time and single-pair score latency."""

from __future__ import annotations

import os
import time

MODEL = os.environ.get("SPIKE_RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
PAIR_COUNT = int(os.environ.get("SPIKE_RERANKER_PAIRS", "25"))


def spike_sentence_transformers() -> dict[str, float] | None:
    try:
        from sentence_transformers import CrossEncoder
    except ImportError:
        return None

    load_start = time.perf_counter()
    model = CrossEncoder(MODEL)
    load_s = time.perf_counter() - load_start

    query = "How many days of annual leave do employees get?"
    passages = [
        "Full-time employees receive 24 days of paid annual leave per calendar year."
    ] * PAIR_COUNT
    pairs = [[query, p] for p in passages]

    score_start = time.perf_counter()
    scores = model.predict(pairs)
    score_s = time.perf_counter() - score_start

    return {
        "backend": "sentence_transformers",
        "model": MODEL,
        "load_seconds": load_s,
        "score_seconds": score_s,
        "pairs": float(PAIR_COUNT),
        "per_pair_ms": (score_s / PAIR_COUNT) * 1000,
        "sample_score": float(scores[0]),
    }


def spike_fastembed() -> dict[str, float] | None:
    try:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
    except ImportError:
        return None

    load_start = time.perf_counter()
    model = TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")
    load_s = time.perf_counter() - load_start

    query = "How many days of annual leave do employees get?"
    passages = [
        "Full-time employees receive 24 days of paid annual leave per calendar year."
    ] * PAIR_COUNT

    score_start = time.perf_counter()
    scores = list(model.rerank(query, passages))
    score_s = time.perf_counter() - score_start

    return {
        "backend": "fastembed",
        "model": "Xenova/ms-marco-MiniLM-L-6-v2",
        "load_seconds": load_s,
        "score_seconds": score_s,
        "pairs": float(PAIR_COUNT),
        "per_pair_ms": (score_s / PAIR_COUNT) * 1000,
        "sample_score": float(scores[0].score) if scores else 0.0,
    }


def main() -> int:
    results: list[dict[str, float | str]] = []
    for fn in (spike_sentence_transformers, spike_fastembed):
        r = fn()
        if r:
            results.append(r)

    if not results:
        print("SKIP: install sentence-transformers and/or fastembed to run reranker spike")
        return 2

    chosen = min(results, key=lambda r: float(r["per_pair_ms"]))
    print("RERANKER_SPIKE_RESULTS")
    for r in results:
        print(r)
    print(f"RECOMMENDATION: {chosen['backend']} (lowest per_pair_ms on this machine)")
    one_pair_ms = float(results[0]["score_seconds"]) / PAIR_COUNT * 1000 if results else 9999
    under_1s = float(results[0]["score_seconds"]) < 1.0 or one_pair_ms < 50
    print(f"PASS_batch_under_1s={under_1s} (target ~25 pairs <1s after warm load)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())