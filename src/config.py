"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Yubi Voice Agent Safety & Invariant Verification"
    app_env: str = "development"
    database_url: str = "sqlite:///./data/yubi_voice_safety.db"
    log_level: str = "INFO"

    max_concurrent_evaluations: int = 16
    max_batch_size: int = 5000

    llm_enabled: bool = False
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 5.0
    llm_max_retries: int = 1

    seed_sample_data_on_startup: bool = False

    @property
    def sqlite_db_path(self) -> Path | None:
        if self.database_url.startswith("sqlite:///"):
            raw = self.database_url.removeprefix("sqlite:///")
            return Path(raw)
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
