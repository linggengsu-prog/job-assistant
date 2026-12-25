from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db, init_db
from app.errors import AppError
from app.schemas import BackupRestoreRequest, ok_response
from app.services.backup import (
    build_export_rows,
    create_backup,
    export_csv_bytes,
    list_backups,
    restore_backup,
)

router = APIRouter(tags=["data"])


@router.get("/backups")
def get_backups() -> dict[str, Any]:
    return ok_response(list_backups())


@router.post("/backup")
def trigger_backup() -> dict[str, Any]:
    return ok_response(create_backup(prefix="job_assistant"))


@router.post("/backup/restore")
def trigger_restore(payload: BackupRestoreRequest) -> dict[str, Any]:
    if settings.demo_mode:
        raise AppError(
            403,
            "DEMO_MODE_READONLY_GUARD",
            "云端演示环境已禁止覆盖恢复数据库，防止影响其他访客体验。",
        )
    result = restore_backup(payload.filename)
    init_db()
    return ok_response(result)


@router.get("/export")
def export_jobs(
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
) -> Response:
    rows = build_export_rows(db)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if format == "csv":
        content = export_csv_bytes(rows)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="job_assistant_{stamp}.csv"'
            },
        )
    content = json.dumps(
        {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "count": len(rows),
            "items": rows,
        },
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")
    return Response(
        content=content,
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="job_assistant_{stamp}.json"'
        },
    )
