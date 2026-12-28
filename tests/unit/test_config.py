import pytest

from src.config import Settings


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MODEL_ID", raising=False)
    settings = Settings(_env_file=None)

    assert settings.model_id == "jp.anthropic.claude-sonnet-4-6"
    assert settings.max_feed_entries == 10
    assert settings.default_feed_entries == 5
    assert settings.max_summary_chars == 100
    assert settings.request_timeout_sec == 10.0


def test_settings_reads_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
    monkeypatch.setenv("MAX_FEED_ENTRIES", "20")
    settings = Settings(_env_file=None)

    assert settings.model_id == "anthropic.claude-3-5-sonnet-20241022-v2:0"
    assert settings.max_feed_entries == 20
