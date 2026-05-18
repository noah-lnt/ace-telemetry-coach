"""Collector control: start, stop, status, logs."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Query

from ..config import get_settings
from ..schemas import CollectorStartResponse, CollectorStatusOut
from ..services.process_manager import ProcessManager

router = APIRouter(prefix="/collector", tags=["collector"])

ACE_STATUS_LABELS = {0: "OFF", 1: "REPLAY", 2: "LIVE", 3: "PAUSE"}

# A status file older than this is considered stale (collector likely crashed)
STALE_THRESHOLD = timedelta(seconds=5)


def _read_status_file(path: Path) -> dict:
    import json

    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _is_stale(last_tick_at: str | None) -> bool:
    if not last_tick_at:
        return True
    try:
        ts = datetime.fromisoformat(last_tick_at)
    except ValueError:
        return True
    return datetime.now() - ts > STALE_THRESHOLD


@router.get("/status", response_model=CollectorStatusOut)
def get_status() -> CollectorStatusOut:
    s = get_settings()
    pm = ProcessManager(s)
    running = pm.is_running()
    pid = pm.get_pid()

    data = _read_status_file(s.collector_status_file)
    stale = _is_stale(data.get("last_tick_at"))

    ace_status = int(data.get("ace_status") or 0)
    return CollectorStatusOut(
        running=running,
        pid=pid,
        started_at=data.get("started_at"),
        last_tick_at=data.get("last_tick_at"),
        stale=stale and running,
        connected=bool(data.get("connected", False)) and not stale,
        ace_status=ace_status,
        ace_status_label=ACE_STATUS_LABELS.get(ace_status, "UNKNOWN"),
        car=data.get("car", ""),
        track=data.get("track", ""),
        session_id=data.get("session_id"),
        current_lap_id=data.get("current_lap_id"),
        current_lap_number=int(data.get("current_lap_number") or 0),
        samples_in_current_lap=int(data.get("samples_in_current_lap") or 0),
        last_completed_lap_time_ms=data.get("last_completed_lap_time_ms"),
        last_error=data.get("last_error", ""),
        sample_rate_hz=int(data.get("sample_rate_hz") or 25),
    )


@router.post("/start", response_model=CollectorStartResponse)
def start_collector() -> CollectorStartResponse:
    pm = ProcessManager(get_settings())
    ok, pid, msg = pm.start()
    return CollectorStartResponse(ok=ok, pid=pid, message=msg)


@router.post("/stop", response_model=CollectorStartResponse)
def stop_collector() -> CollectorStartResponse:
    pm = ProcessManager(get_settings())
    ok, msg = pm.stop()
    return CollectorStartResponse(ok=ok, pid=None, message=msg)


@router.post("/restart", response_model=CollectorStartResponse)
def restart_collector() -> CollectorStartResponse:
    pm = ProcessManager(get_settings())
    pm.stop()
    ok, pid, msg = pm.start()
    return CollectorStartResponse(ok=ok, pid=pid, message=msg)


@router.get("/logs")
def get_logs(lines: int = Query(100, ge=1, le=2000)) -> dict:
    pm = ProcessManager(get_settings())
    return {"log": pm.tail_log(lines=lines)}
