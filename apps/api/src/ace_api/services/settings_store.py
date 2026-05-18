"""Settings stored in the DB `settings` table (key/value)."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def get_setting(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.execute(
        text("SELECT value FROM settings WHERE setting_key = :k"), {"k": key}
    ).fetchone()
    return row[0] if row else default


def get_all_settings(db: Session) -> dict[str, str]:
    rows = db.execute(text("SELECT setting_key, value FROM settings")).all()
    return {r[0]: r[1] for r in rows}


def set_setting(db: Session, key: str, value: str) -> None:
    db.execute(
        text(
            """
            INSERT INTO settings (setting_key, value)
            VALUES (:k, :v)
            ON DUPLICATE KEY UPDATE value = VALUES(value)
            """
        ),
        {"k": key, "v": value},
    )
    db.commit()


# Settings that are read by the AI flow with sensible defaults
AI_SETTINGS_DEFAULTS: dict[str, str] = {
    "ai_model": "qwen3:32b",
    "ai_system_prompt": (
        "Tu es un coach de pilotage expert sur simulateur de course (Assetto Corsa Evo). "
        "Tu analyses la télémétrie d'un tour et fournis des conseils précis et actionnables. "
        "Style: direct, technique, comme un ingénieur de course pro. Réponds toujours en français."
    ),
    "corner_speed_threshold_kmh": "160",
    "collector_sample_rate_hz": "25",
}


def get_ai_model(db: Session) -> str:
    return get_setting(db, "ai_model", AI_SETTINGS_DEFAULTS["ai_model"]) or "qwen3:32b"


def get_ai_system_prompt(db: Session) -> str:
    return (
        get_setting(db, "ai_system_prompt", AI_SETTINGS_DEFAULTS["ai_system_prompt"])
        or AI_SETTINGS_DEFAULTS["ai_system_prompt"]
    )


def get_corner_speed_threshold(db: Session) -> float:
    val = get_setting(db, "corner_speed_threshold_kmh", "160")
    try:
        return float(val)
    except (TypeError, ValueError):
        return 160.0
