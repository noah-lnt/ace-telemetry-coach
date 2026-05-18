"""Database access for the collector. Bulk inserts via SQLAlchemy core."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Engine,
    create_engine,
    text,
)


def make_engine(database_url: str) -> Engine:
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=3600,
        future=True,
    )


def get_setting(engine: Engine, key: str, default: str = "") -> str:
    """Read a single key/value from the shared `settings` table."""
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT value FROM settings WHERE setting_key = :k"), {"k": key}
        ).fetchone()
        return row[0] if row else default


def create_session(
    engine: Engine, *, car: str, track: str, track_length: float | None, player: str | None
) -> int:
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                INSERT INTO sessions (car, track, track_length, player)
                VALUES (:car, :track, :track_length, :player)
                """
            ),
            {"car": car, "track": track, "track_length": track_length, "player": player},
        )
        return int(result.lastrowid)


def end_session(engine: Engine, session_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE sessions SET ended_at = :now WHERE id = :id"),
            {"now": datetime.now(), "id": session_id},
        )


def create_lap(engine: Engine, *, session_id: int, lap_number: int) -> int:
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                INSERT INTO laps (session_id, lap_number)
                VALUES (:session_id, :lap_number)
                """
            ),
            {"session_id": session_id, "lap_number": lap_number},
        )
        return int(result.lastrowid)


def finalize_lap(
    engine: Engine, *, lap_id: int, lap_time_ms: int, is_valid: bool = True
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE laps SET lap_time_ms = :t, is_valid = :v WHERE id = :id
                """
            ),
            {"t": lap_time_ms, "v": is_valid, "id": lap_id},
        )


TELEMETRY_INSERT = text(
    """
    INSERT INTO telemetry (
        lap_id, timestamp_ms, track_position,
        pos_x, pos_y, pos_z,
        speed_kmh, throttle, brake, clutch, steer_angle, gear, rpm,
        g_lat, g_long, g_vert,
        abs_active, tc_active,
        brake_temp_fl, brake_temp_fr, brake_temp_rl, brake_temp_rr,
        tyre_temp_fl, tyre_temp_fr, tyre_temp_rl, tyre_temp_rr
    ) VALUES (
        :lap_id, :timestamp_ms, :track_position,
        :pos_x, :pos_y, :pos_z,
        :speed_kmh, :throttle, :brake, :clutch, :steer_angle, :gear, :rpm,
        :g_lat, :g_long, :g_vert,
        :abs_active, :tc_active,
        :brake_temp_fl, :brake_temp_fr, :brake_temp_rl, :brake_temp_rr,
        :tyre_temp_fl, :tyre_temp_fr, :tyre_temp_rl, :tyre_temp_rr
    )
    """
)


def bulk_insert_telemetry(engine: Engine, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with engine.begin() as conn:
        conn.execute(TELEMETRY_INSERT, rows)
