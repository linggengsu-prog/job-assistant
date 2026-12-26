from __future__ import annotations

import asyncio
import json
import random
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.boss_cli import boss_adapter, is_blocking_error, read_risk_lock_state
from app.db import SessionLocal
from app.models import AppSettings, SearchTask, TaskEvent
from app.schemas import AutoCollectUpdate
from app.services.job_ingest import extract_job_items, upsert_job_from_dict
from app.services.screening import get_active_persona

FALLBACK_KEYWORDS = ["方案策划", "产品运营", "项目助理", "销售运营", "售前支持"]


def _safe_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x).strip() for x in parsed if str(x).strip()] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _resolve_keywords(db: Session, cfg: AppSettings) -> tuple[list[str], str]:
    custom = _safe_list(cfg.auto_collect_keywords_json)
    if custom:
        return custom, "custom"
    persona = get_active_persona(db)
    if persona is not None:
        p_kws = _safe_list(persona.recommended_keywords_json)
        if p_kws:
            return p_kws, "persona"
    return list(FALLBACK_KEYWORDS), "default"


def assess_collect_risk(cfg: AppSettings, risk_locked: bool) -> dict[str, Any]:
    """纯本地确定性扩样风险自评（绿/黄/红灯，零网络请求）。"""
    interval_min = max(30, int(cfg.auto_collect_interval_min or 60))
    per_run = max(1, int(cfg.auto_collect_per_run or 5))
    daily_cap = max(1, int(cfg.auto_collect_daily_cap or 20))
    start_h = int(cfg.auto_collect_start_hour if cfg.auto_collect_start_hour is not None else 9)
    end_h = int(cfg.auto_collect_end_hour if cfg.auto_collect_end_hour is not None else 21)
    active_hours = max(1, end_h - start_h)

    est_by_interval = max(1, int(round((active_hours * 60) / interval_min)))
    est_by_quota = max(1, (daily_cap + per_run - 1) // per_run)
    est_daily_requests = min(est_by_interval, est_by_quota) if cfg.auto_collect_enabled else 0

    score = 0
    reasons: list[str] = []

    if risk_locked:
        score += 70
        reasons.append("本机存在未解除的 BOSS 环境风险锁（code 37）")

    if not cfg.auto_collect_enabled:
        if not risk_locked:
            return {
                "level": "green",
                "label": "极低风险（已暂停）",
                "score": 5,
                "est_daily_requests": 0,
                "reasons": ["每小时定时扩样已暂停，日常仅靠「每日一次最推荐」与零风控粘贴"],
                "recommendation": "保持暂停或使用保守节奏，安全系数最高。",
            }
    else:
        if interval_min < 45:
            score += 40
            reasons.append(f"轮询间隔 {interval_min} 分钟偏密（建议 ≥ 90 分钟）")
        elif interval_min < 90:
            score += 20
            reasons.append(f"轮询间隔 {interval_min} 分钟属中等频率（建议 120 分钟更稳）")

        if daily_cap > 90:
            score += 30
            reasons.append(f"每日上限 {daily_cap} 条偏高（建议 ≤ 45 条）")
        elif daily_cap > 60:
            score += 15
            reasons.append(f"每日上限 {daily_cap} 条处于中高位（零浪费模式建议 45 条，约 3 次整页请求）")

        if active_hours > 14:
            score += 15
            reasons.append(f"活跃时段长达 {active_hours} 小时（建议收敛至 10–12 小时）")

        if est_daily_requests >= 8:
            score += 25
            reasons.append(f"预计每日约发起 {est_daily_requests} 次列表请求，存在周期性特征")
        elif est_daily_requests >= 6:
            score += 15
            reasons.append(f"预计每日约发起 {est_daily_requests} 次列表请求（整页零浪费模式下可控制在 3–4 次）")

    if score >= 55:
        level = "red"
        label = "偏激进 · 高风险"
        recommendation = (
            "建议立刻解除风险锁并改用「每日一次最推荐」或「整页批量粘贴」；自动扩样请先暂停或一键套用稳态值。"
            if risk_locked
            else "当前请求频率偏密，建议点击「一键套用零浪费稳态值（120分/整页15条/45上限）」降低请求次数同时不浪费每页样本。"
        )
    elif score >= 20:
        level = "yellow"
        label = "适中 · 可再保守"
        recommendation = "仅抓列表不抓详情风险可控，建议改用「120 分钟 / 整页 15 条 / 45 上限」，同样 3 次请求可多收 3 倍样本。"
    else:
        level = "green"
        label = "零浪费 · 低风险"
        recommendation = "每次请求吃满整页 page=1（不浪费结果），配合长间隔随机抖动与风控熔断较安全。"

    if not reasons:
        reasons.append("仅抓搜索列表 page=1、永不调用 detail 详情接口，且已开启随机抖动与夜间静默")

    return {
        "level": level,
        "label": label,
        "score": min(100, score),
        "est_daily_requests": est_daily_requests,
        "reasons": reasons,
        "recommendation": recommendation,
    }


class AutoSampleCollector:
    """安全低频自动扩样器（6 道硬安全护栏）。

    1. 默认关闭，仅在用户显式开启后才自动调度；
    2. 仅抓搜索列表 page=1，永不调用 detail 详情接口，单轮最多吃满整页 1–30 条（1 个关键词零浪费）；
    3. 间隔下限 30 分钟（建议 120 分钟）+ ±15% 随机抖动；
    4. 每日硬配额（默认 20 条，整页零浪费推荐 45 条，最高 120 条），跨自然日自动清零；
    5. 仅在允许活跃时段（默认 09:00–21:00）自动触发；
    6. 每轮先只读检查风控锁与登录态，绝不删除锁文件；一旦遇到认证/风控阻断错误立即自动关闭并熔断停机。
    """

    def __init__(self) -> None:
        self._bg_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._run_lock = asyncio.Lock()
        self._next_run_at: datetime | None = None

    def start(self) -> None:
        if self._bg_task is not None and not self._bg_task.done():
            return
        self._stop_event = asyncio.Event()
        self._schedule_next_from_db()
        self._bg_task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._bg_task is not None:
            self._bg_task.cancel()
            try:
                await self._bg_task
            except asyncio.CancelledError:
                pass
            self._bg_task = None

    def _schedule_next_from_db(self) -> None:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            if cfg is None or not cfg.auto_collect_enabled:
                self._next_run_at = None
                return
            base_min = max(30, int(cfg.auto_collect_interval_min or 60))
            jittered = base_min * random.uniform(0.85, 1.15)
            self._next_run_at = datetime.now() + timedelta(minutes=jittered)

    def _sync_today_counter(self, cfg: AppSettings) -> None:
        today = _today_str()
        if cfg.auto_collect_today_date != today:
            cfg.auto_collect_today_date = today
            cfg.auto_collect_today_count = 0

    def get_status(self, db: Session) -> dict[str, Any]:
        cfg = db.get(AppSettings, 1)
        if cfg is None:
            return {"enabled": False}
        today = _today_str()
        today_count = (
            int(cfg.auto_collect_today_count or 0)
            if cfg.auto_collect_today_date == today
            else 0
        )
        custom_kws = _safe_list(cfg.auto_collect_keywords_json)
        effective_kws, kw_source = _resolve_keywords(db, cfg)
        cursor = int(cfg.auto_collect_cursor or 0)
        next_kw = effective_kws[cursor % len(effective_kws)] if effective_kws else ""
        risk_lock = read_risk_lock_state()
        return {
            "enabled": bool(cfg.auto_collect_enabled),
            "interval_min": int(cfg.auto_collect_interval_min or 60),
            "per_run": int(cfg.auto_collect_per_run or 5),
            "daily_cap": int(cfg.auto_collect_daily_cap or 20),
            "start_hour": int(cfg.auto_collect_start_hour if cfg.auto_collect_start_hour is not None else 9),
            "end_hour": int(cfg.auto_collect_end_hour if cfg.auto_collect_end_hour is not None else 21),
            "keywords": custom_kws,
            "effective_keywords": effective_kws,
            "keywords_source": kw_source,
            "next_keyword": next_kw,
            "today_count": today_count,
            "today_date": today,
            "last_run_at": cfg.auto_collect_last_run_at or "",
            "last_status": cfg.auto_collect_last_status or "",
            "next_run_at": (
                self._next_run_at.strftime("%Y-%m-%d %H:%M:%S")
                if (cfg.auto_collect_enabled and self._next_run_at is not None)
                else None
            ),
            "risk_locked": bool(risk_lock.get("risk_locked")),
            "running": self._run_lock.locked(),
            "risk_assessment": assess_collect_risk(cfg, bool(risk_lock.get("risk_locked"))),
        }

    def update_config(self, db: Session, payload: AutoCollectUpdate) -> dict[str, Any]:
        cfg = db.get(AppSettings, 1)
        if cfg is None:
            raise RuntimeError("app_settings 尚未初始化")
        cleaned_kws = [k.strip() for k in payload.keywords if k and k.strip()]
        cfg.auto_collect_enabled = bool(payload.enabled)
        cfg.auto_collect_interval_min = payload.interval_min
        cfg.auto_collect_per_run = payload.per_run
        cfg.auto_collect_daily_cap = payload.daily_cap
        cfg.auto_collect_keywords_json = json.dumps(cleaned_kws, ensure_ascii=False)
        cfg.auto_collect_start_hour = payload.start_hour
        cfg.auto_collect_end_hour = payload.end_hour
        if payload.enabled:
            cfg.auto_collect_last_status = "已开启安全低频自动扩样，将在下一个随机窗口执行"
            base_min = max(30, int(payload.interval_min))
            self._next_run_at = datetime.now() + timedelta(
                minutes=base_min * random.uniform(0.85, 1.15)
            )
        else:
            cfg.auto_collect_last_status = cfg.auto_collect_last_status or "已暂停自动扩样"
            self._next_run_at = None
        db.commit()
        db.refresh(cfg)
        return self.get_status(db)

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=60.0)
                break
            except asyncio.TimeoutError:
                pass

            try:
                with SessionLocal() as db:
                    cfg = db.get(AppSettings, 1)
                    if cfg is None or not cfg.auto_collect_enabled:
                        continue
                now = datetime.now()
                if self._next_run_at is None:
                    self._schedule_next_from_db()
                    continue
                if now >= self._next_run_at:
                    await self.run_once(trigger="schedule")
                    self._schedule_next_from_db()
            except Exception:
                self._schedule_next_from_db()

    def _record_status(self, message: str, *, disable: bool = False) -> None:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            if cfg is None:
                return
            cfg.auto_collect_last_run_at = _now_str()
            cfg.auto_collect_last_status = message
            if disable:
                cfg.auto_collect_enabled = False
                self._next_run_at = None
            db.commit()

    async def run_once(self, trigger: str = "manual") -> dict[str, Any]:
        if self._run_lock.locked():
            return {"ran": False, "reason": "already_running", "message": "上一轮扩样尚未完成，请稍候"}

        async with self._run_lock:
            # 护栏 1：只读风控锁检查（绝不绕过或删除锁文件）
            risk_lock = read_risk_lock_state()
            if risk_lock.get("risk_locked"):
                msg = (
                    f"检测到 BOSS 环境风险锁（code {risk_lock.get('platform_code') or '?'}），"
                    "已安全跳过本轮扩样（未发送任何请求）。"
                )
                self._record_status(msg, disable=(trigger == "schedule"))
                return {"ran": False, "reason": "risk_locked", "message": msg}

            # 护栏 2：活跃时段与每日配额检查
            with SessionLocal() as db:
                cfg = db.get(AppSettings, 1)
                if cfg is None:
                    return {"ran": False, "reason": "no_settings", "message": "系统设置未初始化"}
                self._sync_today_counter(cfg)
                now_hour = datetime.now().hour
                if trigger == "schedule" and not (
                    cfg.auto_collect_start_hour <= now_hour < cfg.auto_collect_end_hour
                ):
                    msg = f"当前 {now_hour:02d}:00 不在允许时段（{cfg.auto_collect_start_hour:02d}:00–{cfg.auto_collect_end_hour:02d}:00），已顺延"
                    db.commit()
                    return {"ran": False, "reason": "outside_hours", "message": msg}

                remaining_quota = int(cfg.auto_collect_daily_cap or 20) - int(
                    cfg.auto_collect_today_count or 0
                )
                if remaining_quota <= 0:
                    msg = f"今日已达安全上限（{cfg.auto_collect_daily_cap} 条），明日自动恢复"
                    cfg.auto_collect_last_run_at = _now_str()
                    cfg.auto_collect_last_status = msg
                    db.commit()
                    return {"ran": False, "reason": "daily_cap_reached", "message": msg}

                effective_kws, _ = _resolve_keywords(db, cfg)
                if not effective_kws:
                    return {"ran": False, "reason": "no_keywords", "message": "无可用轮询关键词"}
                cursor = int(cfg.auto_collect_cursor or 0)
                keyword = effective_kws[cursor % len(effective_kws)]
                per_run = min(int(cfg.auto_collect_per_run or 15), remaining_quota, 30)
                active_persona = get_active_persona(db)
                city = (active_persona.target_city if active_persona and active_persona.target_city else "深圳")
                delay_min = max(10, int(cfg.crawl_delay_min_sec or 15))
                delay_max = max(delay_min, int(cfg.crawl_delay_max_sec or 25))
                db.commit()

            # 护栏 3：检查本地登录态
            st = await boss_adapter.status(live=False)
            if not st.ok:
                msg = "BOSS 登录态不可用，已跳过本轮扩样；请在主页打开扫码登录窗口并同步登录态。"
                self._record_status(msg, disable=(trigger == "schedule"))
                return {"ran": False, "reason": "auth_required", "message": msg}

            # 记录任务轨迹（仅抓 page=1 列表，绝不抓 detail）
            with SessionLocal() as db:
                task = SearchTask(
                    task_type="auto_collect",
                    status="running",
                    params_json=json.dumps(
                        {"trigger": trigger, "keyword": keyword, "city": city, "per_run": per_run},
                        ensure_ascii=False,
                    ),
                    total_count=per_run,
                    processed_count=0,
                )
                db.add(task)
                db.commit()
                db.refresh(task)
                task_id = task.id
                db.add(
                    TaskEvent(
                        task_id=task_id,
                        step="auto_collect_start",
                        level="info",
                        message=f"低频扩样开始（{trigger}）：关键词「{keyword}」· {city} · 仅抓列表最多 {per_run} 条",
                        payload_json="{}",
                    )
                )
                db.commit()

            res = await boss_adapter.search(
                keyword,
                city=city,
                page=1,
                no_cache=False,
                delay_range=(delay_min, delay_max),
            )

            if not res.ok:
                blocking = is_blocking_error(res.error_code)
                msg = (
                    f"触发风控/认证保护已自动熔断关闭扩样：{res.error_message or res.error_code}"
                    if blocking
                    else f"本轮扩样失败（关键词「{keyword}」）：{res.error_message or res.error_code}"
                )
                with SessionLocal() as db:
                    task = db.get(SearchTask, task_id)
                    if task is not None:
                        task.status = "failed"
                        task.error_code = res.error_code or "AUTO_COLLECT_FAILED"
                        task.error_message = msg
                    db.add(
                        TaskEvent(
                            task_id=task_id,
                            step="auto_collect_error",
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
                    "keyword": keyword,
                    "blocking": blocking,
                    "message": msg,
                }

            items = extract_job_items(res.data)
            new_count = 0
            upd_count = 0
            processed = 0
            with SessionLocal() as db:
                for raw_item in items:
                    if processed >= per_run:
                        break
                    try:
                        _, is_new = upsert_job_from_dict(db, raw_item)
                    except ValueError:
                        continue
                    processed += 1
                    if is_new:
                        new_count += 1
                    else:
                        upd_count += 1

                cfg = db.get(AppSettings, 1)
                if cfg is not None:
                    self._sync_today_counter(cfg)
                    cfg.auto_collect_today_count = int(cfg.auto_collect_today_count or 0) + processed
                    cfg.auto_collect_cursor = int(cfg.auto_collect_cursor or 0) + 1
                    cfg.auto_collect_last_run_at = _now_str()
                    cfg.auto_collect_last_status = (
                        f"已完成「{keyword}」：处理 {processed} 条（新增 {new_count} / 更新 {upd_count}）"
                    )

                task = db.get(SearchTask, task_id)
                if task is not None:
                    task.status = "completed"
                    task.processed_count = processed
                    task.total_count = processed
                db.add(
                    TaskEvent(
                        task_id=task_id,
                        step="completed",
                        level="success",
                        message=f"低频扩样完成「{keyword}」：新增 {new_count} 条，更新 {upd_count} 条（仅列表零详情请求）",
                        payload_json=json.dumps(
                            {"keyword": keyword, "new": new_count, "updated": upd_count},
                            ensure_ascii=False,
                        ),
                    )
                )
                db.commit()

            msg = f"已完成「{keyword}」：新增 {new_count} 条，更新 {upd_count} 条"
            return {
                "ran": True,
                "ok": True,
                "keyword": keyword,
                "processed": processed,
                "new_count": new_count,
                "updated_count": upd_count,
                "message": msg,
            }


auto_collector = AutoSampleCollector()
