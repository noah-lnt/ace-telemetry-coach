"""Detect corners as local minima of speed along track position."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..schemas import Corner


@dataclass(frozen=True)
class _Sample:
    track_position: float
    speed_kmh: float
    throttle: float
    brake: float
    steer_angle: float
    g_lat: float
    abs_active: float
    tc_active: float


def detect_corners(
    samples: Sequence[dict],
    *,
    window: int = 5,
    max_apex_speed_kmh: float = 160.0,
    brake_threshold: float = 0.05,
) -> list[Corner]:
    """Return detected corners sorted by track position.

    Algorithm:
      1. A sample is an apex candidate if it's a local minimum of speed within
         ±`window` samples AND its speed is below `max_apex_speed_kmh`.
      2. Brake-start = walk backwards from apex while brake > brake_threshold.
      3. Exit point = walk forwards from apex until throttle stays high for 5 samples.
    """
    if len(samples) < window * 2 + 1:
        return []

    sp = [s.get("speed_kmh") or 0.0 for s in samples]
    n = len(samples)
    corners: list[Corner] = []

    i = window
    while i < n - window:
        before = sp[i - window : i]
        after = sp[i + 1 : i + 1 + window]
        if sp[i] < min(before) and sp[i] < min(after) and sp[i] < max_apex_speed_kmh:
            # Brake start: walk back while braking
            bp = i
            while bp > 0 and (samples[bp - 1].get("brake") or 0.0) > brake_threshold:
                bp -= 1

            # Exit point: walk forward until we've had 5 consecutive high-throttle samples
            ex = i
            high_throttle_run = 0
            while ex < n - 1 and high_throttle_run < 5:
                ex += 1
                if (samples[ex].get("throttle") or 0.0) > 0.85:
                    high_throttle_run += 1
                else:
                    high_throttle_run = 0

            brake_window = samples[bp : i + 1]
            corner = Corner(
                number=len(corners) + 1,
                apex_pos=round(samples[i]["track_position"], 4),
                apex_speed_kmh=round(samples[i]["speed_kmh"]),
                entry_speed_kmh=round(samples[bp].get("speed_kmh") or 0.0),
                exit_speed_kmh=round(samples[ex].get("speed_kmh") or 0.0),
                brake_start_pos=round(samples[bp]["track_position"], 4),
                braking_dist_pct=round(
                    samples[i]["track_position"] - samples[bp]["track_position"], 4
                ),
                max_brake_pct=round(
                    max((s.get("brake") or 0.0) for s in brake_window) * 100
                ),
                min_lat_g=round(
                    min((s.get("g_lat") or 0.0) for s in brake_window), 2
                ),
                abs_events=sum(
                    1 for s in brake_window if (s.get("abs_active") or 0.0) > 0.1
                ),
                tc_events=sum(
                    1
                    for s in samples[i : min(i + 20, n)]
                    if (s.get("tc_active") or 0.0) > 0.1
                ),
                avg_apex_steer_deg=round(
                    sum(abs(samples[k].get("steer_angle") or 0.0) for k in range(i - 2, i + 3))
                    / 5,
                    1,
                ),
            )
            corners.append(corner)

            # Skip ahead past the corner to avoid double-detection
            i = ex + window
        else:
            i += 1

    return corners
