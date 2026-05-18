"""API configuration loaded from .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _project_root() -> Path:
    return Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_project_root() / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database (built from DB_* parts or full DATABASE_URL)
    db_host: str = "localhost"
    db_port: int = 3306
    db_name: str = "ace_telemetry"
    db_user: str = "ace"
    db_password: str = "change_me_please"
    database_url: str | None = None

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_cors_origins: str = "http://localhost:5173,http://localhost:5174"

    # Collector subprocess
    collector_cmd: str = "python -m ace_collector"
    collector_cwd: str = str(_project_root() / "apps" / "collector")
    collector_log_dir: str = str(_project_root() / "logs")

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_default_model: str = "qwen3:32b"
    ollama_timeout_seconds: int = 600

    # AI
    ai_max_input_chars: int = 24_000
    ai_max_output_tokens: int = 1500

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]

    @property
    def log_dir(self) -> Path:
        p = Path(self.collector_log_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def collector_status_file(self) -> Path:
        return self.log_dir / "collector.status.json"

    @property
    def collector_pid_file(self) -> Path:
        return self.log_dir / "collector.pid"

    @property
    def collector_log_file(self) -> Path:
        return self.log_dir / "collector.log"


@lru_cache
def get_settings() -> Settings:
    return Settings()
