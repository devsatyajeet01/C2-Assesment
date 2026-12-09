"""Small on-disk caches for embeddings used by eval and re-indexing."""

from __future__ import annotations

import json
from pathlib import Path

from app.config import get_settings


class EmbeddingDiskCache:
    def __init__(self, path: Path | None = None) -> None:
        settings = get_settings()
        self._path = path or (settings.data_dir / "cache" / "embeddings.json")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._data: dict[str, list[float]] = {}
        if self._path.is_file():
            self._data = json.loads(self._path.read_text(encoding="utf-8"))

    def get(self, content_hash: str) -> list[float] | None:
        return self._data.get(content_hash)

    def set(self, content_hash: str, vector: list[float]) -> None:
        self._data[content_hash] = vector

    def save(self) -> None:
        self._path.write_text(json.dumps(self._data), encoding="utf-8")