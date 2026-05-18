"""AI endpoints — analyze a lap, chat about it, list Ollama models."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

log = logging.getLogger("ace_api.ai")

from ..db import get_db
from ..schemas import (
    AIStatus,
    AnalysisOut,
    AnalyzeRequest,
    ChatRequest,
)
from ..services.corner_detection import detect_corners
from ..services.lap_summary import (
    build_lap_summary,
    compute_delta_vs_best,
    find_best_lap_reference,
)
from ..services.ollama import OllamaClient, OllamaError
from ..services.settings_store import (
    get_ai_model,
    get_ai_system_prompt,
    get_corner_speed_threshold,
)
from .laps import _fetch_lap, _fetch_samples

router = APIRouter(prefix="/ai", tags=["ai"])


# ── Status ───────────────────────────────────────────────────────────────────
@router.get("/status", response_model=AIStatus)
async def ai_status(db: Session = Depends(get_db)) -> AIStatus:
    client = OllamaClient()
    default_model = get_ai_model(db)
    reachable = await client.health()
    if not reachable:
        return AIStatus(
            reachable=False,
            base_url=client.base_url,
            default_model=default_model,
            error="Ollama not reachable. Is it running on the host?",
        )
    try:
        models = await client.list_models()
    except Exception as exc:  # noqa: BLE001
        return AIStatus(
            reachable=False,
            base_url=client.base_url,
            default_model=default_model,
            error=str(exc),
        )
    return AIStatus(
        reachable=True,
        base_url=client.base_url,
        default_model=default_model,
        models=models,
    )


# ── Analyze a lap (cached) ───────────────────────────────────────────────────
@router.post("/laps/{lap_id}/analyze", response_model=AnalysisOut)
async def analyze_lap(
    lap_id: int,
    body: AnalyzeRequest = Body(default_factory=AnalyzeRequest),
    db: Session = Depends(get_db),
) -> AnalysisOut:
    lap = _fetch_lap(db, lap_id)
    model = body.model or get_ai_model(db)

    # Reuse the last cached analysis for the same model unless force_refresh
    if not body.force_refresh:
        cached = db.execute(
            text(
                """
                SELECT id, lap_id, model, response, duration_ms, created_at
                FROM ai_analyses
                WHERE lap_id = :id AND model = :model
                ORDER BY created_at DESC LIMIT 1
                """
            ),
            {"id": lap_id, "model": model},
        ).mappings().first()
        if cached:
            return AnalysisOut(**dict(cached))

    # Build the summary
    samples = _fetch_samples(db, lap_id)
    if not samples:
        raise HTTPException(400, "Lap has no telemetry samples")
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
    summary = build_lap_summary(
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

    system_prompt = get_ai_system_prompt(db)
    user_prompt = (
        "Analyse complète de ce tour:\n"
        f"{json.dumps(summary.model_dump(), ensure_ascii=False, indent=2)}\n\n"
        "Fais une analyse détaillée corner par corner, identifie les 3 points de gain "
        "principaux et donne des conseils précis pour améliorer le chrono. "
        "Si un best_lap de référence est fourni avec un delta_vs_best, utilise-le pour "
        "structurer l'analyse autour du temps perdu/gagné par rapport au meilleur tour."
    )

    client = OllamaClient()
    log.info(
        "analyze_lap start  lap_id=%d  model=%s  samples=%d  corners=%d  prompt_chars=%d",
        lap_id, model, len(samples), len(corners), len(user_prompt),
    )
    try:
        response, duration_ms = await client.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
    except OllamaError as exc:
        log.warning("analyze_lap failed  lap_id=%d  err=%s", lap_id, exc)
        raise HTTPException(502, f"Ollama error: {exc}")
    log.info(
        "analyze_lap done   lap_id=%d  duration_ms=%d  response_chars=%d",
        lap_id, duration_ms, len(response),
    )

    # Persist
    result = db.execute(
        text(
            """
            INSERT INTO ai_analyses (lap_id, model, system_prompt, user_prompt, response, duration_ms)
            VALUES (:lap_id, :model, :system_prompt, :user_prompt, :response, :duration_ms)
            """
        ),
        {
            "lap_id": lap_id,
            "model": model,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "response": response,
            "duration_ms": duration_ms,
        },
    )
    db.commit()

    row = db.execute(
        text(
            """
            SELECT id, lap_id, model, response, duration_ms, created_at
            FROM ai_analyses WHERE id = :id
            """
        ),
        {"id": result.lastrowid},
    ).mappings().first()
    return AnalysisOut(**dict(row))


# ── Chat with the coach (no caching) ─────────────────────────────────────────
@router.post("/laps/{lap_id}/chat")
async def chat_about_lap(
    lap_id: int, body: ChatRequest, db: Session = Depends(get_db)
) -> dict:
    lap = _fetch_lap(db, lap_id)
    samples = _fetch_samples(db, lap_id)
    if not samples:
        raise HTTPException(400, "Lap has no telemetry samples")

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
    summary = build_lap_summary(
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

    system_prompt = get_ai_system_prompt(db)
    context = (
        f"Données télémétrie du tour:\n"
        f"{json.dumps(summary.model_dump(), ensure_ascii=False, indent=2)}\n\n"
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    # Prepend the lap context on the first user message to keep responses grounded
    user_msgs_seen = 0
    for m in body.messages:
        if m.role == "user" and user_msgs_seen == 0:
            messages.append({"role": "user", "content": context + m.content})
            user_msgs_seen += 1
        else:
            messages.append({"role": m.role, "content": m.content})
            if m.role == "user":
                user_msgs_seen += 1

    model = body.model or get_ai_model(db)
    client = OllamaClient()
    total_prompt = sum(len(m.get("content", "")) for m in messages)
    log.info(
        "chat_about_lap start  lap_id=%d  model=%s  messages=%d  prompt_chars=%d",
        lap_id, model, len(messages), total_prompt,
    )
    try:
        response, duration_ms = await client.chat(model=model, messages=messages)
    except OllamaError as exc:
        log.warning("chat_about_lap failed  lap_id=%d  err=%s", lap_id, exc)
        raise HTTPException(502, f"Ollama error: {exc}")
    log.info(
        "chat_about_lap done   lap_id=%d  duration_ms=%d  response_chars=%d",
        lap_id, duration_ms, len(response),
    )

    return {"response": response, "duration_ms": duration_ms, "model": model}


# ── Past analyses for a lap ──────────────────────────────────────────────────
@router.get("/laps/{lap_id}/analyses", response_model=list[AnalysisOut])
def list_analyses(lap_id: int, db: Session = Depends(get_db)) -> list[AnalysisOut]:
    rows = db.execute(
        text(
            """
            SELECT id, lap_id, model, response, duration_ms, created_at
            FROM ai_analyses WHERE lap_id = :id
            ORDER BY created_at DESC
            """
        ),
        {"id": lap_id},
    ).mappings().all()
    return [AnalysisOut(**dict(r)) for r in rows]
