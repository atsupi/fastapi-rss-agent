from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    model_id: str = "jp.anthropic.claude-sonnet-4-6"
    max_feed_entries: int = 10
    default_feed_entries: int = 5
    max_summary_chars: int = 100
    request_timeout_sec: float = 10.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
