"""Parse and validate Markdown document front matter."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from app.models import ALLOWED_TEAMS, FRONT_MATTER_FIELDS, DocumentMeta

_FRONT_MATTER_PATTERN = re.compile(
    r"\A---\s*\n(?P<yaml>.+?)\n---\s*\n(?P<body>.*)",
    re.DOTALL,
)


class FrontMatterError(ValueError):
    """Invalid or missing front matter in a document."""


def split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    match = _FRONT_MATTER_PATTERN.match(text)
    if not match:
        raise FrontMatterError("Document must start with YAML front matter between --- markers")
    raw_yaml = match.group("yaml")
    body = match.group("body")
    try:
        data = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        raise FrontMatterError(f"Invalid YAML in front matter: {exc}") from exc
    if not isinstance(data, dict):
        raise FrontMatterError("Front matter must be a YAML mapping")
    return data, body


def _parse_date(value: Any, field: str) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError as exc:
            raise FrontMatterError(f"{field} must be ISO date (YYYY-MM-DD), got {value!r}") from exc
    raise FrontMatterError(f"{field} must be a date string, got {type(value).__name__}")


def _require_str(data: dict[str, Any], field: str) -> str:
    if field not in data or data[field] is None:
        raise FrontMatterError(f"Missing required front matter field: {field}")
    value = data[field]
    if isinstance(value, int | float):
        return str(value)
    if not isinstance(value, str) or not value.strip():
        raise FrontMatterError(f"{field} must be a non-empty string")
    return value.strip()


def document_meta_from_mapping(data: dict[str, Any], source_path: Path) -> DocumentMeta:
    for field in FRONT_MATTER_FIELDS:
        if field not in data:
            raise FrontMatterError(f"Missing required front matter field: {field}")

    team_raw = _require_str(data, "team")
    if team_raw not in ALLOWED_TEAMS:
        raise FrontMatterError(
            f"team must be one of {sorted(ALLOWED_TEAMS)}, got {team_raw!r}"
        )

    return DocumentMeta(
        title=_require_str(data, "title"),
        doc_id=_require_str(data, "doc_id"),
        team=team_raw,  # type: ignore[arg-type]
        date=_parse_date(data["date"], "date"),
        version=_require_str(data, "version"),
        status=_require_str(data, "status"),
        source_path=source_path,
    )


def parse_document(path: Path) -> tuple[DocumentMeta, str]:
    text = path.read_text(encoding="utf-8")
    data, body = split_front_matter(text)
    meta = document_meta_from_mapping(data, path.resolve())
    return meta, body


def parse_document_text(text: str, source_path: Path | None = None) -> tuple[DocumentMeta, str]:
    path = source_path or Path("<memory>")
    data, body = split_front_matter(text)
    meta = document_meta_from_mapping(data, path)
    return meta, body