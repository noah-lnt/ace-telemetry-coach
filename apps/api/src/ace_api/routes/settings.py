"""Settings CRUD — key/value store readable/writable by the dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import SettingOut, SettingUpdate
from ..services.settings_store import get_all_settings, set_setting

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=dict[str, str])
def list_settings(db: Session = Depends(get_db)) -> dict[str, str]:
    return get_all_settings(db)


@router.get("/{key}", response_model=SettingOut)
def get_setting_endpoint(key: str, db: Session = Depends(get_db)) -> SettingOut:
    row = db.execute(
        text("SELECT setting_key, value, updated_at FROM settings WHERE setting_key = :k"),
        {"k": key},
    ).mappings().first()
    if not row:
        raise HTTPException(404, f"Setting '{key}' not found")
    return SettingOut(key=row["setting_key"], value=row["value"], updated_at=row["updated_at"])


@router.put("/{key}", response_model=SettingOut)
def update_setting(key: str, body: SettingUpdate, db: Session = Depends(get_db)) -> SettingOut:
    set_setting(db, key, body.value)
    return get_setting_endpoint(key, db=db)
