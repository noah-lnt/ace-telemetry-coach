"""Health check — DB + Ollama + collector reachability."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..schemas import HealthOut
from ..services.ollama import OllamaClient
from ..services.process_manager import ProcessManager

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health(db: Session = Depends(get_db)) -> HealthOut:
    # Database
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:  # noqa: BLE001
        db_status = f"down: {exc}"

    # Collector
    collector_status = "running" if ProcessManager(get_settings()).is_running() else "stopped"

    # Ollama
    ollama_status = "ok" if await OllamaClient().health() else "down"

    return HealthOut(database=db_status, collector=collector_status, ollama=ollama_status)
