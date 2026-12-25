from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import AppSettings
from app.schemas import SettingsUpdate, ok_response

router = APIRouter(tags=["settings"])


def _mask_key(raw: str) -> str:
    if not raw:
        return ""
    if len(raw) <= 8:
        return "*" * len(raw)
    return f"{raw[:3]}****{raw[-4:]}"


def _serialize_settings(row: AppSettings) -> dict[str, Any]:
    return {
        "ai_mode": row.ai_mode,
        "api_base_url": row.api_base_url,
        "has_api_key": bool(row.api_key_stored),
        "api_key_masked": _mask_key(row.api_key_stored),
        "fast_model": row.fast_model,
        "strong_model": row.strong_model,
        "pii_redaction_enabled": row.pii_redaction_enabled,
        "crawl_max_per_run": row.crawl_max_per_run,
        "crawl_delay_min_sec": row.crawl_delay_min_sec,
        "crawl_delay_max_sec": row.crawl_delay_max_sec,
        "prefer_cdp_browser": bool(row.prefer_cdp_browser),
        "cdp_url": row.cdp_url or "http://127.0.0.1:9222",
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    row = db.get(AppSettings, 1)
    if row is None:
        raise AppError(404, "SETTINGS_NOT_FOUND", "系统设置尚未初始化")
    return ok_response(_serialize_settings(row))


@router.put("/settings")
def update_settings(
    payload: SettingsUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    row = db.get(AppSettings, 1)
    if row is None:
        raise AppError(404, "SETTINGS_NOT_FOUND", "系统设置尚未初始化")

    row.ai_mode = payload.ai_mode
    row.api_base_url = payload.api_base_url.strip()
    if payload.clear_api_key:
        row.api_key_stored = ""
    elif payload.api_key is not None and payload.api_key.strip() != "":
        row.api_key_stored = payload.api_key.strip()
    row.fast_model = payload.fast_model.strip()
    row.strong_model = payload.strong_model.strip()
    row.pii_redaction_enabled = payload.pii_redaction_enabled
    row.crawl_max_per_run = payload.crawl_max_per_run
    row.crawl_delay_min_sec = payload.crawl_delay_min_sec
    row.crawl_delay_max_sec = payload.crawl_delay_max_sec
    row.prefer_cdp_browser = payload.prefer_cdp_browser
    row.cdp_url = payload.cdp_url.strip() or "http://127.0.0.1:9222"

    db.commit()
    db.refresh(row)
    return ok_response(_serialize_settings(row))
