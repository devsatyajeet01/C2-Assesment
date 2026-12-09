"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _require_non_empty(name: str, value: str | None) -> str:
    if value is None or not value.strip():
        raise ValueError(f"{name} must be set and non-empty")
    return value.strip()


def _optional_str(name: str, default: str | None = None) -> str | None:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip()


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


def _path_env(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return Path(raw.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime configuration. Secrets have no defaults."""

    openai_api_key: str | None
    chat_model: str
    embed_model: str
    reranker_model_name: str

    relevance_threshold: float
    retrieval_top_k: int
    rerank_candidate_count: int
    rerank_top_n: int

    sample_docs_dir: Path
    chroma_path: Path
    data_dir: Path
    keys_registry_path: Path
    audit_log_path: Path

    key_pepper: str | None
    chunk_level: str

    ask_rate_limit_per_minute: int
    ask_max_question_length: int

    @classmethod
    def from_env(cls, *, require_openai_key: bool = False) -> Settings:
        openai_api_key = _optional_str("OPENAI_API_KEY")
        if require_openai_key:
            openai_api_key = _require_non_empty("OPENAI_API_KEY", openai_api_key)

        key_pepper = _optional_str("KEY_PEPPER")

        project_root = Path(__file__).resolve().parent.parent
        data_dir = _path_env("DATA_DIR", project_root / "data")

        chunk_level = _optional_str("CHUNK_LEVEL", "subsection") or "subsection"
        if chunk_level not in ("chapter", "subsection"):
            raise ValueError("CHUNK_LEVEL must be 'chapter' or 'subsection'")

        return cls(
            openai_api_key=openai_api_key,
            chat_model=_optional_str("CHAT_MODEL", "gpt-6-luna") or "gpt-6-luna",
            embed_model=_optional_str("EMBED_MODEL", "text-embedding-3-small")
            or "text-embedding-3-small",
            reranker_model_name=_optional_str(
                "RERANKER_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2"
            )
            or "cross-encoder/ms-marco-MiniLM-L-6-v2",
            relevance_threshold=_float_env("RELEVANCE_THRESHOLD", 0.30),
            retrieval_top_k=_int_env("RETRIEVAL_TOP_K", 30),
            rerank_candidate_count=_int_env("RERANK_CANDIDATE_COUNT", 25),
            rerank_top_n=_int_env("RERANK_TOP_N", 8),
            sample_docs_dir=_path_env("SAMPLE_DOCS_DIR", project_root / "sample_docs"),
            chroma_path=_path_env("CHROMA_PATH", data_dir / "chroma"),
            data_dir=data_dir,
            keys_registry_path=_path_env("KEYS_REGISTRY_PATH", data_dir / "keys.json"),
            audit_log_path=_path_env("AUDIT_LOG_PATH", data_dir / "audit.jsonl"),
            key_pepper=key_pepper,
            chunk_level=chunk_level,
            ask_rate_limit_per_minute=_int_env("ASK_RATE_LIMIT_PER_MINUTE", 30),
            ask_max_question_length=_int_env("ASK_MAX_QUESTION_LENGTH", 1000),
        )

    def require_secrets_for_runtime(self) -> None:
        """Call at server startup in production."""
        _require_non_empty("OPENAI_API_KEY", self.openai_api_key)
        _require_non_empty("KEY_PEPPER", self.key_pepper)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


def clear_settings_cache() -> None:
    get_settings.cache_clear()