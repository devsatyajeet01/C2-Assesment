"""API key registry: store hashes only, verify with constant-time comparison."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from pathlib import Path

from app.auth.errors import Unauthorized
from app.auth.principal import Principal
from app.config import Settings, get_settings
from app.models import Team

MIN_KEY_LENGTH = 32


@dataclass(frozen=True, slots=True)
class KeyRecord:
    key_id: str
    team: Team
    status: str
    hash: str


def hash_api_key(raw_key: str, pepper: str) -> str:
    return hmac.new(pepper.encode("utf-8"), raw_key.encode("utf-8"), hashlib.sha256).hexdigest()


def _load_records(path: Path) -> list[KeyRecord]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        KeyRecord(
            key_id=item["key_id"],
            team=item["team"],  # type: ignore[arg-type]
            status=item["status"],
            hash=item["hash"],
        )
        for item in data["keys"]
    ]


def save_registry(path: Path, records: list[KeyRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "keys": [
            {
                "key_id": record.key_id,
                "team": record.team,
                "status": record.status,
                "hash": record.hash,
            }
            for record in records
        ]
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def generate_api_key() -> str:
    return secrets.token_urlsafe(48)


def build_registry_entries(
    pepper: str,
    *,
    hr_key: str,
    finance_key: str,
    general_key: str,
    revoked_key: str,
) -> list[KeyRecord]:
    for label, key in (
        ("hr_key", hr_key),
        ("finance_key", finance_key),
        ("general_key", general_key),
        ("revoked_key", revoked_key),
    ):
        if len(key) < MIN_KEY_LENGTH:
            raise ValueError(f"{label} must be at least {MIN_KEY_LENGTH} characters")
    return [
        KeyRecord("hr_key", "hr", "active", hash_api_key(hr_key, pepper)),
        KeyRecord("finance_key", "finance", "active", hash_api_key(finance_key, pepper)),
        KeyRecord("general_key", "general", "active", hash_api_key(general_key, pepper)),
        KeyRecord("revoked_key", "general", "revoked", hash_api_key(revoked_key, pepper)),
    ]


def authenticate(raw_key: str | None, settings: Settings | None = None) -> Principal:
    if raw_key is None or not raw_key.strip():
        raise Unauthorized("API key required")
    settings = settings or get_settings()
    pepper = settings.key_pepper
    if not pepper:
        raise Unauthorized("API key required")

    registry_path = settings.keys_registry_path
    if not registry_path.is_file():
        raise Unauthorized("API key required")

    records = _load_records(registry_path)
    candidate = hash_api_key(raw_key.strip(), pepper)
    for record in records:
        if not hmac.compare_digest(candidate, record.hash):
            continue
        if record.status != "active":
            raise Unauthorized("API key required")
        return Principal(key_id=record.key_id, team=record.team)

    raise Unauthorized("API key required")