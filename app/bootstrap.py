"""Container and production startup: validate secrets, registry, and search index."""

from __future__ import annotations

import logging
import os
import sys

from app.auth.keys import MIN_KEY_LENGTH, build_registry_entries, save_registry
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_PLACEHOLDER_MARKERS = (
    "changeme",
    "change-me",
    "replace-me",
    "replace_me",
    "your-api",
    "placeholder",
    "sk-replace",
    "insert-key",
    "todo",
)


def _looks_like_placeholder(name: str, value: str) -> bool:
    stripped = value.strip()
    if len(stripped) < MIN_KEY_LENGTH:
        raise SystemExit(f"{name} must be at least {MIN_KEY_LENGTH} characters")
    lower = stripped.lower()
    for marker in _PLACEHOLDER_MARKERS:
        if marker in lower:
            raise SystemExit(f"{name} looks like a placeholder; set a real value")
    return False


def validate_runtime_secrets(settings: Settings) -> None:
    """Refuse to start with missing or weak secrets (Docker entrypoint and production)."""
    settings.require_secrets_for_runtime()
    pepper = settings.key_pepper
    if pepper is None:
        raise SystemExit("KEY_PEPPER must be set")
    _looks_like_placeholder("KEY_PEPPER", pepper)

    openai_key = settings.openai_api_key
    if openai_key is None:
        raise SystemExit("OPENAI_API_KEY must be set")
    if len(openai_key.strip()) < 20:
        raise SystemExit("OPENAI_API_KEY is too short")
    lower = openai_key.strip().lower()
    for marker in _PLACEHOLDER_MARKERS:
        if marker in lower:
            raise SystemExit("OPENAI_API_KEY looks like a placeholder; set a real value")

    for env_name in (
        "HR_API_KEY",
        "FINANCE_API_KEY",
        "GENERAL_API_KEY",
        "REVOKED_API_KEY",
    ):
        raw = os.environ.get(env_name)
        if raw is None or not raw.strip():
            raise SystemExit(f"{env_name} must be set for registry bootstrap")
        _looks_like_placeholder(env_name, raw)


def ensure_key_registry(settings: Settings) -> None:
    """Write hashed keys.json from env when the mounted data volume has no registry yet."""
    path = settings.keys_registry_path
    if path.is_file():
        logger.info("key_registry_present path=%s", path)
        return

    pepper = settings.key_pepper
    if pepper is None:
        raise SystemExit("KEY_PEPPER must be set")

    records = build_registry_entries(
        pepper,
        hr_key=os.environ["HR_API_KEY"].strip(),
        finance_key=os.environ["FINANCE_API_KEY"].strip(),
        general_key=os.environ["GENERAL_API_KEY"].strip(),
        revoked_key=os.environ["REVOKED_API_KEY"].strip(),
    )
    save_registry(path, records)
    logger.info("key_registry_created path=%s", path)


def _is_chroma_store_failure(exc: BaseException) -> bool:
    """Chroma Rust/SQLite panics when opening a store built on another OS or Chroma version."""
    return type(exc).__name__ == "PanicException"


def ensure_search_index(settings: Settings) -> None:
    """Ingest and embed only when manifest content hashes change (no-op on unchanged docs)."""
    from app.clients.openai_embedder import OpenAIEmbedder
    from app.ingest.indexer import build_index, clear_persisted_index

    embedder = OpenAIEmbedder(settings)
    for attempt in range(2):
        try:
            stats, _ = build_index(embedder, settings=settings)
            break
        except BaseException as exc:
            if attempt == 0 and _is_chroma_store_failure(exc):
                logger.warning(
                    "Chroma store could not open (%s). This often happens when ./data/chroma "
                    "was built on Windows and is bind-mounted into Linux Docker. "
                    "Clearing index artifacts and rebuilding once.",
                    exc,
                )
                clear_persisted_index(settings)
                continue
            raise
    logger.info(
        "index_ready chunks=%s new_embeddings=%s cache_hits=%s removed=%s",
        stats.chunks_indexed,
        stats.embeddings_computed,
        stats.embeddings_from_cache,
        stats.chunks_removed,
    )


def prepare_runtime() -> None:
    """Full startup sequence for Docker entrypoint."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    validate_runtime_secrets(settings)
    ensure_key_registry(settings)
    ensure_search_index(settings)


def main() -> None:
    prepare_runtime()
    sys.exit(0)


if __name__ == "__main__":
    main()