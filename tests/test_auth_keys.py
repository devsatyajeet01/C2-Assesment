from __future__ import annotations

from pathlib import Path

import pytest
from app.auth.errors import Unauthorized
from app.auth.keys import (
    authenticate,
    build_registry_entries,
    generate_api_key,
    hash_api_key,
    save_registry,
)
from app.config import Settings, clear_settings_cache


@pytest.fixture
def key_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pepper = "test-pepper-" + "x" * 16
    hr = generate_api_key()
    finance = generate_api_key()
    general = generate_api_key()
    revoked = generate_api_key()
    registry = tmp_path / "keys.json"
    save_registry(
        registry,
        build_registry_entries(
            pepper,
            hr_key=hr,
            finance_key=finance,
            general_key=general,
            revoked_key=revoked,
        ),
    )
    monkeypatch.setenv("KEY_PEPPER", pepper)
    monkeypatch.setenv("KEYS_REGISTRY_PATH", str(registry))
    clear_settings_cache()
    settings = Settings.from_env()
    return settings, hr, finance, general, revoked


def test_authenticate_valid_team_keys(key_env) -> None:
    settings, hr, finance, general, _ = key_env
    assert authenticate(hr, settings).team == "hr"
    assert authenticate(finance, settings).team == "finance"
    assert authenticate(general, settings).team == "general"


def test_authenticate_missing_or_invalid_raises(key_env) -> None:
    settings, hr, _, _, _ = key_env
    with pytest.raises(Unauthorized, match="API key required"):
        authenticate(None, settings)
    with pytest.raises(Unauthorized, match="API key required"):
        authenticate("", settings)
    with pytest.raises(Unauthorized, match="API key required"):
        authenticate(hr + "x", settings)


def test_authenticate_revoked_raises(key_env) -> None:
    settings, _, _, _, revoked = key_env
    with pytest.raises(Unauthorized, match="API key required"):
        authenticate(revoked, settings)


def test_registry_stores_hashes_only(tmp_path: Path) -> None:
    raw = generate_api_key()
    pepper = "pepper-" + "y" * 20
    path = tmp_path / "keys.json"
    save_registry(
        path,
        build_registry_entries(
            pepper,
            hr_key=raw,
            finance_key=generate_api_key(),
            general_key=generate_api_key(),
            revoked_key=generate_api_key(),
        ),
    )
    text = path.read_text(encoding="utf-8")
    assert raw not in text
    assert hash_api_key(raw, pepper) in text