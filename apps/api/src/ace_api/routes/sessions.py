"""Sessions list and detail endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import LapOut, SessionOut

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionOut])
def list_sessions(
    limit: int = Query(50, le=200),
    offset: int = 0,
    car: str | None = None,
    track: str | None = None,
    db: Session = Depends(get_db),
) -> list[SessionOut]:
    where = []
    params: dict = {"limit": limit, "offset": offset}
    if car:
        where.append("car LIKE :car")
        params["car"] = f"%{car}%"
    if track:
        where.append("track LIKE :track")
        params["track"] = f"%{track}%"
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    rows = db.execute(
        text(
            f"""
            SELECT s.id, s.created_at, s.ended_at, s.car, s.track, s.track_length,
                   s.player, s.notes,
                   COUNT(l.id)         AS lap_count,
                   MIN(NULLIF(l.lap_time_ms, 0)) AS best_lap_time_ms
            FROM sessions s
            LEFT JOIN laps l ON l.session_id = s.id AND l.is_valid = 1
            {where_sql}
            GROUP BY s.id
            ORDER BY s.created_at DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    ).mappings().all()

    return [SessionOut(**dict(r)) for r in rows]


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)) -> SessionOut:
    row = db.execute(
        text(
            """
            SELECT s.id, s.created_at, s.ended_at, s.car, s.track, s.track_length,
                   s.player, s.notes,
                   COUNT(l.id)         AS lap_count,
                   MIN(NULLIF(l.lap_time_ms, 0)) AS best_lap_time_ms
            FROM sessions s
            LEFT JOIN laps l ON l.session_id = s.id AND l.is_valid = 1
            WHERE s.id = :id
            GROUP BY s.id
            """
        ),
        {"id": session_id},
    ).mappings().first()
    if not row:
        raise HTTPException(404, "Session not found")
    return SessionOut(**dict(row))


@router.get("/{session_id}/laps", response_model=list[LapOut])
def list_session_laps(session_id: int, db: Session = Depends(get_db)) -> list[LapOut]:
    rows = db.execute(
        text(
            """
            SELECT l.id, l.session_id, l.lap_number, l.lap_time_ms, l.is_valid,
                   l.is_outlap, l.fuel_used, l.created_at,
                   COUNT(t.id) AS sample_count
            FROM laps l
            LEFT JOIN telemetry t ON t.lap_id = l.id
            WHERE l.session_id = :id
            GROUP BY l.id
            ORDER BY l.lap_number ASC
            """
        ),
        {"id": session_id},
    ).mappings().all()
    return [LapOut(**dict(r)) for r in rows]


@router.delete("/{session_id}")
def delete_session(session_id: int, db: Session = Depends(get_db)) -> dict:
    res = db.execute(text("DELETE FROM sessions WHERE id = :id"), {"id": session_id})
    db.commit()
    return {"deleted": res.rowcount}
