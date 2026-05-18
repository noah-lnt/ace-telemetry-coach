"""Build the compact summary fed to the LLM coach."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..schemas import Corner, LapSummary


def format_lap_time(ms: int | None) -> str:
    if not ms:
        return "--"
    m = ms // 60_000
    s = (ms % 60_000) / 1000
    return f"{m}:{s:06.3f}"


def find_best_lap_reference(
    db: Session, *, track: str, car: str | None, exclude_lap_id: int | None
) -> dict | None:
    """Look up the fastest valid lap on the same (car, track) for delta context.

    Returns {lap_id, lap_time_ms, lap_time} or None when there's nothing to
    compare against — e.g. it's the first valid lap on this track/car.
    """
    where = [
        "l.lap_time_ms IS NOT NULL",
        "l.is_valid = TRUE",
        "s.track = :track",
    ]
    params: dict = {"track": track}
    if car and car != "unknown":
        where.append("s.car = :car")
        params["car"] = car
    if exclude_lap_id is not None:
        where.append("l.id != :exclude")
        params["exclude"] = exclude_lap_id
    row = db.execute(
        text(
            f"""
            SELECT l.id, l.lap_time_ms
            FROM laps l
            JOIN sessions s ON s.id = l.session_id
            WHERE {' AND '.join(where)}
            ORDER BY l.lap_time_ms ASC
            LIMIT 1
            """
        ),
        params,
    ).mappings().first()
    if not row:
        return None
    return {
        "lap_id": row["id"],
        "lap_time_ms": row["lap_time_ms"],
        "lap_time": format_lap_time(row["lap_time_ms"]),
    }


def compute_delta_vs_best(
    *, lap_time_ms: int | None, best_lap_time_ms: int | None
) -> dict | None:
    if not lap_time_ms or not best_lap_time_ms:
        return None
    delta_ms = lap_time_ms - best_lap_time_ms
    sign = "+" if delta_ms >= 0 else "-"
    secs = abs(delta_ms) / 1000.0
    return {
        "delta_ms": delta_ms,
        "delta_seconds_pretty": f"{sign}{secs:.3f}s",
    }


def build_lap_summary(
    *,
    car: str,
    track: str,
    lap_number: int,
    lap_time_ms: int | None,
    is_valid: bool,
    samples: Sequence[dict],
    corners: list[Corner],
    track_length_m: float | None = None,
    best_lap: dict | None = None,
    delta_vs_best: dict | None = None,
) -> LapSummary:
    n = len(samples)
    stats: dict = {}
    if n:
        speeds = [s.get("speed_kmh") or 0.0 for s in samples]
        throttles = [s.get("throttle") or 0.0 for s in samples]
        brakes = [s.get("brake") or 0.0 for s in samples]
        stats = {
            "avg_speed_kmh": round(sum(speeds) / n, 1),
            "max_speed_kmh": round(max(speeds)),
            "min_speed_kmh": round(min(speeds)),
            "braking_pct": round(sum(1 for b in brakes if b > 0.05) / n * 100, 1),
            "full_throttle_pct": round(sum(1 for t in throttles if t > 0.9) / n * 100, 1),
            "coast_pct": round(
                sum(1 for i in range(n) if throttles[i] < 0.05 and brakes[i] < 0.05) / n * 100,
                1,
            ),
            "abs_events": sum(
                1 for s in samples if (s.get("abs_active") or 0.0) > 0.1
            ),
            "tc_events": sum(
                1 for s in samples if (s.get("tc_active") or 0.0) > 0.1
            ),
            "avg_tyre_temp_fl": _avg(samples, "tyre_temp_fl"),
            "avg_tyre_temp_fr": _avg(samples, "tyre_temp_fr"),
            "avg_brake_temp_front": round(
                ((_avg(samples, "brake_temp_fl") or 0) + (_avg(samples, "brake_temp_fr") or 0)) / 2,
                0,
            )
            or None,
        }

    return LapSummary(
        car=car,
        track=track,
        track_length_m=track_length_m,
        lap_number=lap_number,
        lap_time=format_lap_time(lap_time_ms),
        lap_time_ms=lap_time_ms,
        is_valid=is_valid,
        stats=stats,
        corners=corners[:12],  # cap at 12 corners to keep prompt small
        best_lap=best_lap,
        delta_vs_best=delta_vs_best,
    )


def _avg(samples: Sequence[dict], key: str) -> float | None:
    vals = [s[key] for s in samples if s.get(key) is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 1)
