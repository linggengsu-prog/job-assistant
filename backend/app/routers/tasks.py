from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import SearchTask, TaskEvent
from app.schemas import TaskControlRequest, ok_response
from app.services.task_runner import task_manager

router = APIRouter(tags=["tasks"])


def _safe_json(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


@router.get("/tasks")
def list_tasks(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        db.execute(select(SearchTask).order_by(desc(SearchTask.created_at)).limit(limit))
        .scalars()
        .all()
    )
    items = [
        {
            "id": t.id,
            "task_type": t.task_type,
            "status": t.status,
            "params": _safe_json(t.params_json),
            "total_count": t.total_count,
            "processed_count": t.processed_count,
            "error_code": t.error_code,
            "error_message": t.error_message,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        }
        for t in rows
    ]
    return ok_response(items, meta={"total": len(items)})


@router.get("/tasks/{task_id}")
def get_task_detail(task_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    task = db.get(SearchTask, task_id)
    if task is None:
        raise AppError(404, "TASK_NOT_FOUND", f"未找到任务记录 #{task_id}")

    events = (
        db.execute(
            select(TaskEvent)
            .where(TaskEvent.task_id == task_id)
            .order_by(asc(TaskEvent.created_at))
        )
        .scalars()
        .all()
    )
    return ok_response(
        {
            "id": task.id,
            "task_type": task.task_type,
            "status": task.status,
            "params": _safe_json(task.params_json),
            "total_count": task.total_count,
            "processed_count": task.processed_count,
            "error_code": task.error_code,
            "error_message": task.error_message,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
            "events": [
                {
                    "id": e.id,
                    "step": e.step,
                    "level": e.level,
                    "message": e.message,
                    "payload": _safe_json(e.payload_json),
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
        }
    )


@router.get("/tasks/{task_id}/stream")
async def stream_task_events(task_id: int) -> StreamingResponse:
    return StreamingResponse(
        task_manager.subscribe(task_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/tasks/{task_id}/control")
def control_task(task_id: int, payload: TaskControlRequest) -> dict[str, Any]:
    return ok_response(task_manager.control_task(task_id, payload.action))
