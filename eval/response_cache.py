"""Disk cache for /ask responses (Phase 8 cost control)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

DEFAULT_CACHE_PATH = Path(__file__).resolve().parent / "results" / "ask_cache.json"


def _cache_key(api_key: str, question: str) -> str:
    digest = hashlib.sha256(f"{api_key}\0{question}".encode("utf-8")).hexdigest()
    return digest


class AskResponseCache:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_CACHE_PATH
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._data: dict[str, Any] = {}
        if self._path.is_file():
            self._data = json.loads(self._path.read_text(encoding="utf-8"))

    def get(self, api_key: str, question: str) -> dict[str, Any] | None:
        return self._data.get(_cache_key(api_key, question))

    def set(self, api_key: str, question: str, payload: dict[str, Any]) -> None:
        self._data[_cache_key(api_key, question)] = payload
        self._path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")