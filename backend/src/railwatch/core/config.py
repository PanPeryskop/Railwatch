from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAILWATCH_", env_file=".env", extra="ignore")

    database_url: str = ""
    timezone: str = "Europe/Warsaw"
    koleo_concurrency: int = 4
    koleo_min_interval_ms: int = 250
    browser_service_url: str = "http://127.0.0.1:8100"
    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3:8b"
    llm_timeout_s: int = 600
    data_dir: Path = Path("data")
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
