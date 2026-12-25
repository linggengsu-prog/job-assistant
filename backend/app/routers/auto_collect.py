from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.schemas import AutoCollectUpdate, DailyRecommendUpdate, KbSyncRequest, ok_response
from app.services.auto_collector import auto_collector
from app.services.daily_recommend import daily_recommend_service
from app.services.kb_sync import sync_job_gaps_to_kb

router = APIRouter(tags=["auto-collect"])


@router.get("/auto-collect")
def get_auto_collect_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    return ok_response(auto_collector.get_status(db))


@router.put("/auto-collect")
def update_auto_collect_config(
    payload: AutoCollectUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    return ok_response(auto_collector.update_config(db, payload))


@router.post("/auto-collect/run-now")
async def run_auto_collect_now(db: Session = Depends(get_db)) -> dict[str, Any]:
    if settings.demo_mode:
        state = auto_collector.get_status(db)
        return ok_response(
            {
                "result": {
                    "ran": False,
                    "ok": False,
                    "reason": "demo_mode",
                    "message": "云端演示模式下已停用后台自动扩样，请在本地桌面版中连接 BOSS 后启用。",
                },
                "state": state,
            }
        )
    result = await auto_collector.run_once(trigger="manual")
    state = auto_collector.get_status(db)
    return ok_response({"result": result, "state": state})


@router.get("/daily-recommend")
def get_daily_recommend(db: Session = Depends(get_db)) -> dict[str, Any]:
    return ok_response(daily_recommend_service.get_state(db))


@router.put("/daily-recommend")
def update_daily_recommend(
    payload: DailyRecommendUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    return ok_response(daily_recommend_service.update_config(db, payload))


@router.post("/daily-recommend/check-catchup")
async def check_daily_recommend_catchup(db: Session = Depends(get_db)) -> dict[str, Any]:
    if settings.demo_mode:
        state = daily_recommend_service.get_state(db)
        return ok_response(
            {
                "result": {
                    "ran": False,
                    "ok": True,
                    "reason": "demo_mode",
                    "message": "在线演示模式：已展示今日预置推荐岗位。",
                },
                "state": state,
            }
        )
    result = await daily_recommend_service.run_once(trigger="startup_catchup", force=False)
    state = daily_recommend_service.get_state(db)
    return ok_response({"result": result, "state": state})


@router.post("/daily-recommend/run-now")
async def run_daily_recommend_now(db: Session = Depends(get_db)) -> dict[str, Any]:
    if settings.demo_mode:
        state = daily_recommend_service.get_state(db)
        return ok_response(
            {
                "result": {
                    "ran": False,
                    "ok": False,
                    "reason": "demo_mode",
                    "message": "云端演示模式下不连接真实 BOSS，已内置每日推荐示例岗位。",
                },
                "state": state,
            }
        )
    result = await daily_recommend_service.run_once(trigger="manual", force=True)
    state = daily_recommend_service.get_state(db)
    return ok_response({"result": result, "state": state})


@router.post("/daily-recommend/sync-kb")
def sync_daily_best_to_kb(
    payload: KbSyncRequest | None = None, db: Session = Depends(get_db)
) -> dict[str, Any]:
    target_job_id = payload.job_id if payload is not None else None
    sync_result = sync_job_gaps_to_kb(db, job_id=target_job_id)
    state = daily_recommend_service.get_state(db)
    return ok_response({"sync_result": sync_result, "state": state})
