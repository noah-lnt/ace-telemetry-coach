"""Lap detail, telemetry samples and corner detection endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import Corner, LapCompareEntry, LapSummary, LapWithSession, TelemetrySample
from ..services.corner_detection import detect_corners
from ..services.lap_summary import (
    build_lap_summary,
    compute_delta_vs_best,
    find_best_lap_reference,
)
from ..services.settings_store import get_corner_speed_threshold

router = APIRouter(prefix="/laps", tags=["laps"])


def _fetch_lap(db: Session, lap_id: int) -> dict:
    row = db.execute(
        text(
            """
            SELECT l.id, l.session_id, l.lap_number, l.lap_time_ms, l.is_valid,
                   l.is_outlap, l.fuel_used, l.created_at,
                   s.car AS car, s.track AS track, s.track_length AS track_length,
                   COUNT(t.id) AS sample_count
            FROM laps l
            JOIN sessions s ON s.id = l.session_id
            LEFT JOIN telemetry t ON t.lap_id = l.id
            WHERE l.id = :id
            GROUP BY l.id
            """
        ),
        {"id": lap_id},
    ).mappings().first()
    if not row:
        raise HTTPException(404, "Lap not found")
    return dict(row)


def _fetch_samples(db: Session, lap_id: int, downsample: int = 1) -> list[dict]:
    if downsample <= 1:
        rows = db.execute(
            text(
                """
                SELECT timestamp_ms, track_position, pos_x, pos_y, pos_z,
                       speed_kmh, throttle, brake, clutch, steer_angle, gear, rpm,
                       g_lat, g_long, g_vert, abs_active, tc_active,
                       brake_temp_fl, brake_temp_fr, brake_temp_rl, brake_temp_rr,
                       tyre_temp_fl, tyre_temp_fr, tyre_temp_rl, tyre_temp_rr
                FROM telemetry
                WHERE lap_id = :id
                ORDER BY timestamp_ms ASC
                """
            ),
            {"id": lap_id},
        ).mappings().all()
    else:
        # Modulo-based downsampling at DB level for large laps
        rows = db.execute(
            text(
                """
                SELECT * FROM (
                    SELECT @row := @row + 1 AS rn,
                           timestamp_ms, track_position, pos_x, pos_y, pos_z,
                           speed_kmh, throttle, brake, clutch, steer_angle, gear, rpm,
                           g_lat, g_long, g_vert, abs_active, tc_active,
                           brake_temp_fl, brake_temp_fr, brake_temp_rl, brake_temp_rr,
                           tyre_temp_fl, tyre_temp_fr, tyre_temp_rl, tyre_temp_rr
                    FROM telemetry, (SELECT @row := 0) r
                    WHERE lap_id = :id
                    ORDER BY timestamp_ms ASC
                ) t
                WHERE rn % :ds = 0
                """
            ),
            {"id": lap_id, "ds": downsample},
        ).mappings().all()
    return [dict(r) for r in rows]


@router.get("", response_model=list[LapWithSession])
def list_laps(
    track: str | None = Query(None, description="Filter by track name (exact match)"),
    car: str | None = Query(None, description="Filter by car name (exact match)"),
    exclude: int | None = Query(None, description="Lap id to exclude from results"),
    only_valid: bool = Query(True, description="Filter out invalid laps"),
    limit: int = Query(20, ge=1, le=100),
    order: str = Query(
        "time",
        description="Sort order: 'time' (fastest first), 'recent' (newest first)",
        pattern="^(time|recent)$",
    ),
    db: Session = Depends(get_db),
) -> list[LapWithSession]:
    """List laps across sessions, useful for cross-session lap comparison."""
    order_by = "l.lap_time_ms ASC" if order == "time" else "l.created_at DESC"
    where: list[str] = ["l.lap_time_ms IS NOT NULL"]
    params: dict = {"limit": limit}
    if track is not None:
        where.append("s.track = :track")
        params["track"] = track
    if car is not None:
        where.append("s.car = :car")
        params["car"] = car
    if exclude is not None:
        where.append("l.id != :exclude")
        params["exclude"] = exclude
    if only_valid:
        where.append("l.is_valid = TRUE")
    rows = db.execute(
        text(
            f"""
            SELECT l.id, l.session_id, l.lap_number, l.lap_time_ms, l.is_valid,
                   l.is_outlap, l.fuel_used, l.created_at,
                   s.car AS car, s.track AS track,
                   COUNT(t.id) AS sample_count
            FROM laps l
            JOIN sessions s ON s.id = l.session_id
            LEFT JOIN telemetry t ON t.lap_id = l.id
            WHERE {' AND '.join(where)}
            GROUP BY l.id
            ORDER BY {order_by}
            LIMIT :limit
            """
        ),
        params,
    ).mappings().all()
    return [LapWithSession(**dict(r)) for r in rows]


@router.get("/best", response_model=LapWithSession | None)
def get_best_lap(
    track: str = Query(..., description="Track name (exact match)"),
    car: str | None = Query(None, description="Car name (exact match), optional"),
    exclude: int | None = Query(None, description="Lap id to exclude (e.g. current)"),
    db: Session = Depends(get_db),
) -> LapWithSession | None:
    """Return the fastest valid lap on the given track (optionally car-scoped)."""
    where = ["l.lap_time_ms IS NOT NULL", "l.is_valid = TRUE", "s.track = :track"]
    params: dict = {"track": track}
    if car is not None:
        where.append("s.car = :car")
        params["car"] = car
    if exclude is not None:
        where.append("l.id != :exclude")
        params["exclude"] = exclude
    row = db.execute(
        text(
            f"""
            SELECT l.id, l.session_id, l.lap_number, l.lap_time_ms, l.is_valid,
                   l.is_outlap, l.fuel_used, l.created_at,
                   s.car AS car, s.track AS track,
                   COUNT(t.id) AS sample_count
            FROM laps l
            JOIN sessions s ON s.id = l.session_id
            LEFT JOIN telemetry t ON t.lap_id = l.id
            WHERE {' AND '.join(where)}
            GROUP BY l.id
            ORDER BY l.lap_time_ms ASC
            LIMIT 1
            """
        ),
        params,
    ).mappings().first()
    if not row:
        return None
    return LapWithSession(**dict(row))


@router.get("/compare", response_model=list[LapCompareEntry])
def compare_laps(
    ids: str = Query(..., description="Comma-separated lap IDs, max 4"),
    downsample: int = Query(3, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[LapCompareEntry]:
    """Return per-lap samples for side-by-side comparison.

    Samples come downsampled (default ~8 Hz from 25 Hz) to keep the payload
    small even with 4 laps. The frontend aligns laps on `track_position`
    rather than `timestamp_ms` so apex matches apex regardless of chrono.
    """
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()][:4]
    except ValueError:
        raise HTTPException(400, "ids must be a comma-separated list of integers")
    if not id_list:
        raise HTTPException(400, "ids is required (e.g. ?ids=1,2,3)")

    out: list[LapCompareEntry] = []
    for lap_id in id_list:
        try:
            lap = _fetch_lap(db, lap_id)
        except HTTPException:
            continue  # silently skip missing ids
        samples = _fetch_samples(db, lap_id, downsample)
        out.append(
            LapCompareEntry(
                lap_id=lap_id,
                lap_number=lap["lap_number"],
                lap_time_ms=lap.get("lap_time_ms"),
                car=lap.get("car"),
                track=lap.get("track"),
                samples=[TelemetrySample(**s) for s in samples],
            )
        )
    return out


@router.get("/{lap_id}", response_model=LapWithSession)
def get_lap(lap_id: int, db: Session = Depends(get_db)) -> LapWithSession:
    return LapWithSession(**_fetch_lap(db, lap_id))


@router.get("/{lap_id}/samples", response_model=list[TelemetrySample])
def get_lap_samples(
    lap_id: int,
    downsample: int = Query(1, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[TelemetrySample]:
    _fetch_lap(db, lap_id)  # 404 if missing
    return [TelemetrySample(**r) for r in _fetch_samples(db, lap_id, downsample)]


@router.get("/{lap_id}/corners", response_model=list[Corner])
def get_lap_corners(lap_id: int, db: Session = Depends(get_db)) -> list[Corner]:
    _fetch_lap(db, lap_id)
    threshold = get_corner_speed_threshold(db)
    samples = _fetch_samples(db, lap_id)
    return detect_corners(samples, max_apex_speed_kmh=threshold)


@router.get("/{lap_id}/summary", response_model=LapSummary)
def get_lap_summary(lap_id: int, db: Session = Depends(get_db)) -> LapSummary:
    lap = _fetch_lap(db, lap_id)
    samples = _fetch_samples(db, lap_id)
    threshold = get_corner_speed_threshold(db)
    corners = detect_corners(samples, max_apex_speed_kmh=threshold)
    best_lap = find_best_lap_reference(
        db,
        track=lap.get("track") or "",
        car=lap.get("car"),
        exclude_lap_id=lap_id,
    )
    delta = compute_delta_vs_best(
        lap_time_ms=lap.get("lap_time_ms"),
        best_lap_time_ms=best_lap["lap_time_ms"] if best_lap else None,
    )
    return build_lap_summary(
        car=lap.get("car") or "unknown",
        track=lap.get("track") or "unknown",
        track_length_m=lap.get("track_length"),
        lap_number=lap["lap_number"],
        lap_time_ms=lap.get("lap_time_ms"),
        is_valid=bool(lap.get("is_valid", True)),
        samples=samples,
        corners=corners,
        best_lap=best_lap,
        delta_vs_best=delta,
    )


@router.delete("/{lap_id}")
def delete_lap(lap_id: int, db: Session = Depends(get_db)) -> dict:
    res = db.execute(text("DELETE FROM laps WHERE id = :id"), {"id": lap_id})
    db.commit()
    return {"deleted": res.rowcount}
