"""FastAPI app factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routes import ai, collector, health, laps, sessions, settings


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="ACE Telemetry Coach API",
        version="0.1.0",
        description="Local API for Assetto Corsa Evo telemetry collection and AI coaching.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(sessions.router)
    app.include_router(laps.router)
    app.include_router(collector.router)
    app.include_router(ai.router)
    app.include_router(settings.router)

    return app


app = create_app()
