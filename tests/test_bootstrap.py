"""Tests for Docker startup validation and registry bootstrap."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app.auth.keys import hash_api_key
from app.bootstrap import ensure_key_registry, validate_runtime_secrets
from app.config import Settings, clear_settings_cache


def _strong_secret(suffix: str = "x") -> str:
    return ("a" * 31) + suffix


@pytest.fixture
def secrets_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    pepper = _strong_secret("p")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-" + ("b" * 40))
    monkeypatch.setenv("KEY_PEPPER", pepper)
    monkeypatch.setenv("HR_API_KEY", _strong_secret("1"))
    monkeypatch.setenv("FINANCE_API_KEY", _strong_secret("2"))
    monkeypatch.setenv("GENERAL_API_KEY", _strong_secret("3"))
    monkeypatch.setenv("REVOKED_API_KEY", _strong_secret("4"))
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    clear_settings_cache()
    return data_dir


def test_validate_runtime_secrets_rejects_placeholder(
    monkeypatch: pytest.MonkeyPatch, secrets_env: Path
) -> None:
    monkeypatch.setenv("HR_API_KEY", "sk-replace-with-real-key-from-create-keys-script")
    clear_settings_cache()
    settings = Settings.from_env()
    with pytest.raises(SystemExit, match="placeholder"):
        validate_runtime_secrets(settings)


def test_ensure_key_registry_creates_hashed_registry(
    secrets_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings.from_env()
    registry = settings.keys_registry_path
    assert not registry.is_file()

    ensure_key_registry(settings)

    assert registry.is_file()
    payload = json.loads(registry.read_text(encoding="utf-8"))
    hashes = {item["key_id"]: item["hash"] for item in payload["keys"]}
    pepper = os.environ["KEY_PEPPER"]
    assert hashes["hr_key"] == hash_api_key(os.environ["HR_API_KEY"], pepper)
    assert all("BEGIN" not in h for h in hashes.values())


def test_clear_persisted_index_removes_chroma_and_manifest(
    secrets_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings.from_env()
    settings.chroma_path.mkdir(parents=True)
    (settings.chroma_path / "stub").write_text("x", encoding="utf-8")
    manifest = settings.data_dir / "index_manifest_subsection.json"
    manifest.write_text("{}", encoding="utf-8")

    from app.ingest.indexer import clear_persisted_index

    clear_persisted_index(settings)
    assert not settings.chroma_path.exists()
    assert not manifest.is_file()


def test_ensure_key_registry_skips_when_present(secrets_env: Path) -> None:
    settings = Settings.from_env()
    ensure_key_registry(settings)
    mtime_first = settings.keys_registry_path.stat().st_mtime
    ensure_key_registry(settings)
    assert settings.keys_registry_path.stat().st_mtime == mtime_first