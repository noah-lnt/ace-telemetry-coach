"""Pydantic schemas — the wire format between API and dashboard."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    ended_at: datetime | None = None
    car: str
    track: str
    track_length: float | None = None
    player: str | None = None
    notes: str | None = None
    lap_count: int = 0
    best_lap_time_ms: int | None = None


class LapOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    lap_number: int
    lap_time_ms: int | None = None
    is_valid: bool = True
    is_outlap: bool = False
    fuel_used: float | None = None
    created_at: datetime
    sample_count: int = 0


class LapWithSession(LapOut):
    car: str | None = None
    track: str | None = None


class TelemetrySample(BaseModel):
    track_position: float
    timestamp_ms: int
    pos_x: float | None = None
    pos_y: float | None = None
    pos_z: float | None = None
    speed_kmh: float
    throttle: float
    brake: float
    clutch: float | None = None
    steer_angle: float | None = None
    gear: int | None = None
    rpm: int | None = None
    g_lat: float | None = None
    g_long: float | None = None
    g_vert: float | None = None
    abs_active: float | None = None
    tc_active: float | None = None
    brake_temp_fl: float | None = None
    brake_temp_fr: float | None = None
    brake_temp_rl: float | None = None
    brake_temp_rr: float | None = None
    tyre_temp_fl: float | None = None
    tyre_temp_fr: float | None = None
    tyre_temp_rl: float | None = None
    tyre_temp_rr: float | None = None


class Corner(BaseModel):
    number: int
    apex_pos: float
    apex_speed_kmh: int
    entry_speed_kmh: int
    exit_speed_kmh: int
    brake_start_pos: float
    braking_dist_pct: float
    max_brake_pct: int
    min_lat_g: float
    abs_events: int
    tc_events: int
    avg_apex_steer_deg: float


class LapSummary(BaseModel):
    """Compact summary fed to the LLM."""

    car: str
    track: str
    track_length_m: float | None = None
    lap_number: int
    lap_time: str
    lap_time_ms: int | None = None
    is_valid: bool = True
    stats: dict[str, Any] = Field(default_factory=dict)
    corners: list[Corner] = Field(default_factory=list)
    # Reference best lap on the same (car, track) — None if no comparable lap
    # exists yet. Populated only when there is at least one other valid lap.
    best_lap: dict[str, Any] | None = None
    delta_vs_best: dict[str, Any] | None = None


class LapCompareEntry(BaseModel):
    """One lap inside a /laps/compare response."""

    lap_id: int
    lap_number: int
    lap_time_ms: int | None
    car: str | None
    track: str | None
    samples: list["TelemetrySample"] = Field(default_factory=list)


class CollectorStatusOut(BaseModel):
    running: bool
    pid: int | None = None
    started_at: str | None = None
    last_tick_at: str | None = None
    stale: bool = False
    connected: bool = False
    ace_status: int = 0
    ace_status_label: str = "OFF"
    car: str = ""
    track: str = ""
    session_id: int | None = None
    current_lap_id: int | None = None
    current_lap_number: int = 0
    samples_in_current_lap: int = 0
    last_completed_lap_time_ms: int | None = None
    last_error: str = ""
    sample_rate_hz: int = 25


class CollectorStartResponse(BaseModel):
    ok: bool
    pid: int | None = None
    message: str = ""


class OllamaModel(BaseModel):
    name: str
    size_bytes: int | None = None
    modified_at: str | None = None
    parameter_size: str | None = None
    quantization: str | None = None


class AIStatus(BaseModel):
    reachable: bool
    base_url: str
    default_model: str
    models: list[OllamaModel] = Field(default_factory=list)
    error: str | None = None


class AnalyzeRequest(BaseModel):
    model: str | None = None
    force_refresh: bool = False


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    model: str | None = None


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lap_id: int
    model: str
    response: str
    duration_ms: int | None = None
    created_at: datetime


class SettingOut(BaseModel):
    key: str
    value: str
    updated_at: datetime | None = None


class SettingUpdate(BaseModel):
    value: str


class HealthOut(BaseModel):
    api: str = "ok"
    database: str
    collector: str
    ollama: str
