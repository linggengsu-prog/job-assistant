from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.schemas import RecalibrateRunRequest, ok_response
from app.services.recalibrate import get_workspace_health_status, run_local_recalibration

router = APIRouter(tags=["recalibrate"])


@router.get("/recalibrate/status")
def recalibrate_status(
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ok_response(get_workspace_health_status(db, persona_id))


@router.post("/recalibrate/run")
def recalibrate_run(
    payload: RecalibrateRunRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        result = run_local_recalibration(
            db,
            persona_id=payload.persona_id,
            sync_resume_hash=payload.sync_resume_hash,
            bump_version=payload.bump_version,
        )
    except ValueError as exc:
        raise AppError(400, "RECALIBRATE_FAILED", str(exc)) from exc
    return ok_response(result)
