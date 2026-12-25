from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.boss_cli import resolve_boss_bin
from app.config import settings
from app.db import get_db, get_journal_mode
from app.models import AppSettings, Company, Job, JobAnalysis, SearchTask
from app.schemas import ok_response

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    boss_path = resolve_boss_bin()
    app_settings = db.get(AppSettings, 1)
    counts = {
        "jobs": db.execute(select(func.count(Job.id))).scalar() or 0,
        "companies": db.execute(select(func.count(Company.id))).scalar() or 0,
        "analyses": db.execute(select(func.count(JobAnalysis.id))).scalar() or 0,
        "tasks": db.execute(select(func.count(SearchTask.id))).scalar() or 0,
    }
    return ok_response(
        {
            "app_name": settings.app_name,
            "version": settings.app_version,
            "status": "healthy",
            "sqlite_journal_mode": get_journal_mode(),
            "boss_cli_found": bool(boss_path),
            "boss_cli_path": boss_path or "",
            "ai_mode": app_settings.ai_mode if app_settings else "agent",
            "demo_mode": settings.demo_mode,
            "counts": counts,
        }
    )
