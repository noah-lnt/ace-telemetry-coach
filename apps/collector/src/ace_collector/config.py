"""Runtime configuration loaded from environment variables / .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _project_root() -> Path:
    return Path(__file__).resolve().parents[4]


load_dotenv(_project_root() / ".env", override=False)


@dataclass(frozen=True)
class Config:
    database_url: str
    sample_rate_hz: int
    min_speed_kmh: float
    log_dir: Path

    @classmethod
    def from_env(cls) -> Config:
        url = os.getenv("DATABASE_URL")
        if not url:
            host = os.getenv("DB_HOST", "localhost")
            port = os.getenv("DB_PORT", "3306")
            name = os.getenv("DB_NAME", "ace_telemetry")
            user = os.getenv("DB_USER", "ace")
            pwd = os.getenv("DB_PASSWORD", "change_me_please")
            url = f"mysql+pymysql://{user}:{pwd}@{host}:{port}/{name}?charset=utf8mb4"

        log_dir = Path(os.getenv("COLLECTOR_LOG_DIR", _project_root() / "logs")).resolve()
        log_dir.mkdir(parents=True, exist_ok=True)

        return cls(
            database_url=url,
            sample_rate_hz=int(os.getenv("COLLECTOR_SAMPLE_RATE_HZ", "25")),
            min_speed_kmh=float(os.getenv("COLLECTOR_MIN_SPEED_KMH", "5")),
            log_dir=log_dir,
        )
