"""Structured audit logging (no raw keys or document bodies)."""

from __future__ import annotations

import json
import re
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.config import get_settings

Outcome = Literal["ok", "not_found", "unauthorized", "error"]
_KEY_LIKE = re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|[A-Za-z0-9_-]{32,})\b")


def _redact(text: str) -> str:
    return _KEY_LIKE.sub("[REDACTED]", text)


@dataclass(slots=True)
class AuditLogger:
    path: Path | None = None
    _file: Any = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.path is None:
            self.path = get_settings().audit_log_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("a", encoding="utf-8")

    def log(
        self,
        *,
        tool: str,
        outcome: Outcome,
        key_id: str | None = None,
        team: str | None = None,
        query: str | None = None,
        result_count: int | None = None,
        latency_ms: float | None = None,
        request_id: str | None = None,
        ask_phases: dict[str, float] | None = None,
    ) -> None:
        query_part = _redact((query or "")[:500])
        entry: dict[str, Any] = {
            "time": datetime.now(UTC).isoformat(),
            "request_id": request_id or str(uuid.uuid4()),
            "tool": tool,
            "outcome": outcome,
            "key_id": key_id,
            "team": team,
            "query": query_part or None,
            "result_count": result_count,
            "latency_ms": round(latency_ms, 2) if latency_ms is not None else None,
        }
        if ask_phases:
            entry["ask_phases"] = {k: round(v, 2) for k, v in ask_phases.items()}
        line = json.dumps(entry, ensure_ascii=False)
        print(line, file=sys.stdout, flush=True)
        self._file.write(line + "\n")
        self._file.flush()

    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None