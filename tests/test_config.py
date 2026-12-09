import pytest
from app.config import Settings, clear_settings_cache, get_settings


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    clear_settings_cache()
    yield
    clear_settings_cache()


def test_settings_defaults_without_secrets():
    settings = Settings.from_env()
    assert settings.openai_api_key is None
    assert settings.key_pepper is None
    assert settings.chat_model == "gpt-6-luna"
    assert settings.embed_model == "text-embedding-3-small"
    assert settings.chunk_level == "subsection"


def test_require_openai_key_when_flag_set(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        Settings.from_env(require_openai_key=True)


def test_invalid_chunk_level(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CHUNK_LEVEL", "invalid")
    with pytest.raises(ValueError, match="CHUNK_LEVEL"):
        Settings.from_env()


def test_get_settings_reads_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RETRIEVAL_TOP_K", "42")
    clear_settings_cache()
    assert get_settings().retrieval_top_k == 42