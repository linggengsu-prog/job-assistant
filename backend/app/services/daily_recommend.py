from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.adapters.boss_cli import boss_adapter, is_blocking_error, read_risk_lock_state
from app.db import SessionLocal
from app.models import AppSettings, Company, Job, SearchTask, TaskEvent
from app.schemas import DailyRecommendUpdate
from app.services.job_ingest import extract_job_items, upsert_job_from_dict
from app.services.kb_sync import KB_ROOT, sync_job_gaps_to_kb
from app.services.screening import ensure_persona_states, get_active_persona


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _safe_int_list(raw: str | None) -> list[int]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [int(x) for x in parsed if str(x).isdigit()]
    except (json.JSONDecodeError, ValueError):
        pass
    return []


def _safe_str_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x) for x in parsed if x] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _build_deep_eval_prompt(pending_items: list[dict[str, Any]], persona_name: str) -> str:
    if not pending_items:
        return ""
    lines = [
        f"请帮我对以下 {len(pending_items)} 个「今日 BOSS 推荐 · 通过排雷漏斗」的新岗位做深度介绍、全网公司真实背调与五维评估（当前画像：{persona_name}）：",
        "",
    ]
    for it in pending_items:
        lines.append(
            f"- #{it['job_id']} {it['title']} @ {it['company_name']}（{it['salary_raw'] or '面议'} · {it['city']}{'·' + it['district'] if it['district'] else ''} · {it['experience'] or '经验不限'}/{it['education'] or '学历不限'}）"
        )
    lines.extend(
        [
            "",
            "要求：严禁虚构评价，所有公司事实须附真实出处链接；未披露维度如实留空（null）；完成后写入本地 SQLite 供工作台展示。",
        ]
    )
    return "\n".join(lines)


class DailyRecommendService:
    """每日首次打开自动补跑 1 次 BOSS 个性化最推荐（严格一天最多 1 次，仅列表不拉详情）。"""

    def __init__(self) -> None:
        self._run_lock = asyncio.Lock()

    def get_state(self, db: Session) -> dict[str, Any]:
        cfg = db.get(AppSettings, 1)
        if cfg is None:
            return {"enabled": False, "ran_today": False, "today_jobs": []}
        today = _today_str()
        last_date = (cfg.daily_recommend_last_date or "").strip()
        ran_today = last_date == today
        risk_lock = read_risk_lock_state()
        job_ids = _safe_int_list(cfg.daily_recommend_job_ids_json)

        active_persona = get_active_persona(db)
        active_pid = active_persona.id if active_persona is not None else None
        persona_name = active_persona.name if active_persona is not None else "基础求职档案"

        today_jobs: list[dict[str, Any]] = []
        filtered_count = 0
        pending_eval: list[dict[str, Any]] = []

        if job_ids:
            rows = (
                db.execute(
                    select(Job)
                    .options(
                        joinedload(Job.company).joinedload(Company.intel),
                        joinedload(Job.analyses),
                    )
                    .where(Job.id.in_(job_ids))
                )
                .unique()
                .scalars()
                .all()
            )
            row_map = {j.id: j for j in rows}
            state_map = (
                ensure_persona_states(db, active_persona, jobs=rows)
                if active_persona is not None
                else {}
            )

            for jid in job_ids:
                job = row_map.get(jid)
                if job is None:
                    continue
                pst = state_map.get(job.id)
                sc_status = (
                    (pst.screen_status if pst is not None else job.screen_status)
                    or "qualified"
                )
                if sc_status not in ("qualified", "manual_rescued"):
                    filtered_count += 1
                    continue

                scoped_a = (
                    [a for a in job.analyses if a.persona_id == active_pid]
                    if active_pid is not None
                    else list(job.analyses)
                )
                latest_a = max(scoped_a, key=lambda x: x.created_at) if scoped_a else None
                intel = job.company.intel if job.company else None
                intel_done = intel is not None and intel.status == "completed"
                v_light = (
                    intel.verdict_light
                    if (intel_done and intel.verdict_light in ("green", "yellow", "red"))
                    else None
                )
                item = {
                    "job_id": job.id,
                    "title": job.title,
                    "company_name": job.company.name if job.company else "未知公司",
                    "company_scale": job.company.scale if job.company else "",
                    "salary_raw": job.salary_raw,
                    "city": job.city,
                    "district": job.district,
                    "experience": job.experience,
                    "education": job.education,
                    "hr_active_status": job.hr_active_status,
                    "has_full_jd": bool(job.jd_text and len(job.jd_text.strip()) >= 30),
                    "intel_status": intel.status if intel else "none",
                    "verdict_light": v_light,
                    "total_score": round(float(latest_a.total_score), 1) if latest_a else None,
                    "recommend_level": latest_a.recommend_level if latest_a else None,
                    "summary": latest_a.summary if latest_a else "",
                    "highlights": _safe_str_list(latest_a.strengths_json)[:2] if latest_a else [],
                    "risks": _safe_str_list(intel.risk_alerts_json)[:2] if intel_done else [],
                }
                today_jobs.append(item)
                if latest_a is None or not intel_done:
                    pending_eval.append(item)

            today_jobs.sort(
                key=lambda x: (
                    1 if x["verdict_light"] == "green" else 0,
                    x["total_score"] if x["total_score"] is not None else -1.0,
                ),
                reverse=True,
            )

        return {
            "enabled": bool(cfg.daily_recommend_enabled),
            "last_date": last_date,
            "ran_today": ran_today,
            "last_run_at": cfg.daily_recommend_last_run_at or "",
            "last_status": cfg.daily_recommend_last_status or "",
            "risk_locked": bool(risk_lock.get("risk_locked")),
            "running": self._run_lock.locked(),
            "total_fetched": len(job_ids),
            "qualified_count": len(today_jobs),
            "filtered_count": filtered_count,
            "today_jobs": today_jobs,
            "pending_deep_eval_count": len(pending_eval),
            "agent_prompt": _build_deep_eval_prompt(pending_eval[:5], persona_name),
            "auto_sync_kb": bool(cfg.daily_recommend_auto_sync_kb),
            "kb_available": KB_ROOT.is_dir(),
            "last_kb_sync_at": cfg.daily_recommend_last_kb_sync_at or "",
            "last_kb_sync_summary": cfg.daily_recommend_last_kb_sync_summary or "",
        }

    def update_config(self, db: Session, payload: DailyRecommendUpdate) -> dict[str, Any]:
        cfg = db.get(AppSettings, 1)
        if cfg is None:
            raise RuntimeError("app_settings 尚未初始化")
        cfg.daily_recommend_enabled = bool(payload.enabled)
        if payload.auto_sync_kb is not None:
            cfg.daily_recommend_auto_sync_kb = bool(payload.auto_sync_kb)
        db.commit()
        db.refresh(cfg)
        return self.get_state(db)

    def _record_status(self, message: str, *, disable: bool = False) -> None:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            if cfg is None:
                return
            cfg.daily_recommend_last_run_at = _now_str()
            cfg.daily_recommend_last_status = message
            if disable:
                cfg.daily_recommend_enabled = False
            db.commit()

    async def run_once(
        self, trigger: str = "startup_catchup", *, force: bool = False
    ) -> dict[str, Any]:
        if self._run_lock.locked():
            return {"ran": False, "reason": "already_running", "message": "今日推荐正在拉取中"}

        async with self._run_lock:
            today = _today_str()
            with SessionLocal() as db:
                cfg = db.get(AppSettings, 1)
                if cfg is None:
                    return {"ran": False, "reason": "no_settings", "message": "系统设置未初始化"}
                if trigger == "startup_catchup" and not cfg.daily_recommend_enabled:
                    return {"ran": False, "reason": "disabled", "message": "每日推荐自动补跑已关闭"}
                if not force and (cfg.daily_recommend_last_date or "").strip() == today:
                    return {
                        "ran": False,
                        "reason": "already_ran_today",
                        "message": "今日已完成 1 次 BOSS 最推荐拉取，无需重复请求",
                    }
                delay_min = max(10, int(cfg.crawl_delay_min_sec or 15))
                delay_max = max(delay_min, int(cfg.crawl_delay_max_sec or 25))

            # 护栏 1：只读风控锁检查
            risk_lock = read_risk_lock_state()
            if risk_lock.get("risk_locked"):
                msg = (
                    f"检测到 BOSS 环境风险锁（code {risk_lock.get('platform_code') or '?'}），"
                    "今日推荐已安全跳过（未发送请求）。"
                )
                self._record_status(msg)
                return {"ran": False, "reason": "risk_locked", "message": msg}

            # 护栏 2：检查登录态
            st = await boss_adapter.status(live=False)
            if not st.ok:
                msg = "BOSS 登录态不可用，请在主页打开扫码登录窗口并同步登录态。"
                self._record_status(msg)
                return {"ran": False, "reason": "auth_required", "message": msg}

            # 记录任务轨迹
            with SessionLocal() as db:
                task = SearchTask(
                    task_type="daily_recommend",
                    status="running",
                    params_json=json.dumps(
                        {"trigger": trigger, "date": today, "page": 1},
                        ensure_ascii=False,
                    ),
                    total_count=12,
                    processed_count=0,
                )
                db.add(task)
                db.commit()
                db.refresh(task)
                task_id = task.id
                db.add(
                    TaskEvent(
                        task_id=task_id,
                        step="daily_recommend_start",
                        level="info",
                        message=f"今日最推荐开始（{trigger}）：仅抓 1 页个性化推荐列表（不拉详情）",
                        payload_json="{}",
                    )
                )
                db.commit()

            res = await boss_adapter.recommend(page=1, delay_range=(delay_min, delay_max))
            if not res.ok:
                blocking = is_blocking_error(res.error_code)
                msg = (
                    f"今日推荐触发风控/认证保护已自动停用：{res.error_message or res.error_code}"
                    if blocking
                    else f"今日推荐拉取失败：{res.error_message or res.error_code}"
                )
                with SessionLocal() as db:
                    task = db.get(SearchTask, task_id)
                    if task is not None:
                        task.status = "failed"
                        task.error_code = res.error_code or "DAILY_RECOMMEND_FAILED"
                        task.error_message = msg
                    db.add(
                        TaskEvent(
                            task_id=task_id,
                            step="daily_recommend_error",
                            level="error",
                            message=msg,
                            payload_json=json.dumps({"blocking": blocking}, ensure_ascii=False),
                        )
                    )
                    db.commit()
                self._record_status(msg, disable=blocking)
                return {
                    "ran": True,
                    "ok": False,
                    "blocking": blocking,
                    "message": msg,
                }

            items = extract_job_items(res.data)
            collected_ids: list[int] = []
            new_count = 0
            upd_count = 0
            with SessionLocal() as db:
                for raw_item in items[:12]:
                    try:
                        job, is_new = upsert_job_from_dict(db, raw_item)
                    except ValueError:
                        continue
                    if job.id not in collected_ids:
                        collected_ids.append(job.id)
                    if is_new:
                        new_count += 1
                    else:
                        upd_count += 1

                cfg = db.get(AppSettings, 1)
                summary = (
                    f"今日最推荐已完成：拉取 {len(collected_ids)} 条（新增 {new_count} / 更新 {upd_count}），已自动过排雷漏斗"
                )
                if cfg is not None:
                    cfg.daily_recommend_last_date = today
                    cfg.daily_recommend_last_run_at = _now_str()
                    cfg.daily_recommend_last_status = summary
                    cfg.daily_recommend_job_ids_json = json.dumps(collected_ids)

                task = db.get(SearchTask, task_id)
                if task is not None:
                    task.status = "completed"
                    task.processed_count = len(collected_ids)
                    task.total_count = len(collected_ids)
                db.add(
                    TaskEvent(
                        task_id=task_id,
                        step="completed",
                        level="success",
                        message=summary,
                        payload_json=json.dumps(
                            {"date": today, "new": new_count, "updated": upd_count},
                            ensure_ascii=False,
                        ),
                    )
                )
                db.commit()

                # 若开启自动同步且今日推荐已有已分析的最佳岗位，自动按分类写入知识整理插件
                auto_sync_kb = bool(cfg.daily_recommend_auto_sync_kb) if cfg is not None else False
                kb_msg = ""
                if auto_sync_kb and KB_ROOT.is_dir():
                    kb_res = sync_job_gaps_to_kb(db, job_id=None)
                    if kb_res.get("synced"):
                        kb_msg = f"；{kb_res['message']}"

            return {
                "ran": True,
                "ok": True,
                "collected": len(collected_ids),
                "new_count": new_count,
                "updated_count": upd_count,
                "message": summary + kb_msg,
            }


daily_recommend_service = DailyRecommendService()
