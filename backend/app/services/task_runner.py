from __future__ import annotations

import asyncio
import json
import random
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import asc, select

from app.adapters.boss_cli import boss_adapter, is_blocking_error
from app.db import SessionLocal
from app.errors import AppError
from app.models import AppSettings, Job, SearchTask, TaskEvent
from app.schemas import BossSearchRequest
from app.services.job_ingest import (
    extract_job_items,
    merge_detail_into_job,
    upsert_job_from_dict,
)

TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


@dataclass
class TaskControl:
    resume_event: asyncio.Event = field(default_factory=asyncio.Event)
    paused: bool = False
    cancelled: bool = False

    def __post_init__(self) -> None:
        self.resume_event.set()


def _format_sse(event_name: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event_name}\ndata: {payload}\n\n"


class TaskManager:
    def __init__(self) -> None:
        self._controls: dict[int, TaskControl] = {}
        self._subscribers: dict[int, set[asyncio.Queue[dict[str, Any]]]] = {}
        self._bg_tasks: dict[int, asyncio.Task[None]] = {}

    def _get_or_create_control(self, task_id: int) -> TaskControl:
        ctrl = self._controls.get(task_id)
        if ctrl is None:
            ctrl = TaskControl()
            self._controls[task_id] = ctrl
        return ctrl

    def emit(
        self,
        task_id: int,
        step: str,
        message: str,
        *,
        level: str = "info",
        payload: dict[str, Any] | None = None,
        task_status: str | None = None,
        processed: int | None = None,
        total: int | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        event_data: dict[str, Any] = {
            "task_id": task_id,
            "step": step,
            "level": level,
            "message": message,
            "payload": payload or {},
            "created_at": now.isoformat(),
        }
        with SessionLocal() as db:
            ev = TaskEvent(
                task_id=task_id,
                step=step,
                level=level,
                message=message,
                payload_json=json.dumps(payload or {}, ensure_ascii=False),
                created_at=now,
            )
            db.add(ev)
            task = db.get(SearchTask, task_id)
            if task is not None:
                if task_status is not None:
                    task.status = task_status
                if processed is not None:
                    task.processed_count = processed
                if total is not None:
                    task.total_count = total
                if error_code is not None:
                    task.error_code = error_code
                if error_message is not None:
                    task.error_message = error_message
                task.updated_at = now
                event_data["task_status"] = task.status
                event_data["processed_count"] = task.processed_count
                event_data["total_count"] = task.total_count
                event_data["error_code"] = task.error_code
                event_data["error_message"] = task.error_message
            db.flush()
            event_data["id"] = ev.id
            db.commit()

        queues = list(self._subscribers.get(task_id, set()))
        for q in queues:
            q.put_nowait(event_data)
        return event_data

    async def _sleep_interruptible(
        self, task_id: int, seconds: float
    ) -> bool:
        """按 0.5s 粒度休眠，确保暂停/取消可以快速响应。返回 True 表示任务已取消。"""
        ctrl = self._get_or_create_control(task_id)
        remaining = max(0.0, seconds)
        while remaining > 0:
            if ctrl.cancelled:
                return True
            if ctrl.paused:
                await self._wait_if_paused(task_id)
                if ctrl.cancelled:
                    return True
            chunk = min(0.5, remaining)
            await asyncio.sleep(chunk)
            remaining -= chunk
        return ctrl.cancelled

    async def _wait_if_paused(self, task_id: int) -> bool:
        ctrl = self._get_or_create_control(task_id)
        if ctrl.cancelled:
            return True
        if ctrl.paused:
            self.emit(
                task_id,
                "paused",
                "任务已暂停，等待继续或取消",
                level="warn",
                task_status="paused",
            )
            while ctrl.paused and not ctrl.cancelled:
                await ctrl.resume_event.wait()
            if ctrl.cancelled:
                return True
            self.emit(
                task_id,
                "resumed",
                "任务已恢复执行",
                level="info",
                task_status="running",
            )
        return ctrl.cancelled

    def start_search_task(self, req: BossSearchRequest) -> dict[str, Any]:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            cfg_max = cfg.crawl_max_per_run if cfg else 20
            effective_max = min(req.max_results or cfg_max, cfg_max)
            task = SearchTask(
                task_type="search",
                status="running",
                params_json=json.dumps(req.model_dump(), ensure_ascii=False),
                total_count=effective_max,
                processed_count=0,
            )
            db.add(task)
            db.commit()
            db.refresh(task)
            task_id = task.id
            created_at = task.created_at.isoformat() if task.created_at else None

        self._controls[task_id] = TaskControl()
        bg = asyncio.create_task(self._execute_search_task(task_id, req))
        self._bg_tasks[task_id] = bg

        return {
            "id": task_id,
            "task_type": "search",
            "status": "running",
            "total_count": effective_max,
            "processed_count": 0,
            "created_at": created_at,
        }

    async def _execute_search_task(self, task_id: int, req: BossSearchRequest) -> None:
        ctrl = self._get_or_create_control(task_id)
        try:
            with SessionLocal() as db:
                cfg = db.get(AppSettings, 1)
                cfg_max = cfg.crawl_max_per_run if cfg else 20
                delay_min = cfg.crawl_delay_min_sec if cfg else 3
                delay_max = cfg.crawl_delay_max_sec if cfg else 8
            max_results = min(req.max_results or cfg_max, cfg_max)
            delay_range = (delay_min, max(delay_min, delay_max))

            self.emit(
                task_id,
                "preflight",
                f"正在检查 BOSS 本地登录态（单次上限 {max_results} 条，请求间隔 {delay_range[0]}-{delay_range[1]} 秒）",
                task_status="running",
                total=max_results,
                processed=0,
            )

            st = await boss_adapter.status(live=False)
            if not st.ok:
                recovery = st.recovery_action or "请在本地终端执行 boss login 扫码登录"
                self.emit(
                    task_id,
                    "preflight_failed",
                    st.error_message or "BOSS 登录态不可用，已终止搜索任务",
                    level="error",
                    payload={"recovery_action": recovery, "error_code": st.error_code},
                    task_status="failed",
                    error_code=st.error_code or "AUTH_REQUIRED",
                    error_message=st.error_message or "未登录 BOSS 直聘",
                )
                return

            collected_job_ids: list[int] = []
            seen_job_ids: set[int] = set()
            new_count = 0
            updated_count = 0
            request_idx = 0

            for kw in req.keywords:
                for page in range(1, req.max_pages + 1):
                    if len(collected_job_ids) >= max_results:
                        break
                    if await self._wait_if_paused(task_id):
                        self.emit(
                            task_id,
                            "cancelled",
                            f"任务已取消，已保留本次入库/更新的 {len(collected_job_ids)} 条岗位",
                            level="warn",
                            task_status="cancelled",
                            processed=len(collected_job_ids),
                        )
                        return

                    if request_idx > 0:
                        wait_s = random.uniform(delay_range[0], delay_range[1])
                        self.emit(
                            task_id,
                            "throttle",
                            f"频控保护等待 {wait_s:.1f} 秒后继续下一请求",
                            level="info",
                        )
                        if await self._sleep_interruptible(task_id, wait_s):
                            self.emit(
                                task_id,
                                "cancelled",
                                f"任务已取消，已保留 {len(collected_job_ids)} 条岗位",
                                level="warn",
                                task_status="cancelled",
                                processed=len(collected_job_ids),
                            )
                            return

                    request_idx += 1
                    self.emit(
                        task_id,
                        "search_request",
                        f"正在搜索「{kw}」· {req.city} · 第 {page} 页",
                        payload={"keyword": kw, "city": req.city, "page": page},
                    )

                    res = await boss_adapter.search(
                        kw,
                        city=req.city,
                        salary=req.salary,
                        experience=req.experience,
                        education=req.education,
                        industry=req.industry,
                        scale=req.scale,
                        stage=req.stage,
                        job_type=req.job_type,
                        welfare=req.welfare,
                        active=req.active,
                        page=page,
                        no_cache=req.no_cache,
                        delay_range=delay_range,
                    )

                    if not res.ok:
                        blocking = is_blocking_error(res.error_code)
                        prefix = "触发认证/风控保护已停止" if blocking else "搜索请求失败"
                        self.emit(
                            task_id,
                            "search_error",
                            f"{prefix}：{res.error_message or res.error_code}（已保留 {len(collected_job_ids)} 条岗位）",
                            level="error",
                            payload={
                                "error_code": res.error_code,
                                "recovery_action": res.recovery_action,
                                "blocking": blocking,
                            },
                            task_status="failed",
                            processed=len(collected_job_ids),
                            error_code=res.error_code or "BOSS_SEARCH_FAILED",
                            error_message=res.error_message or "搜索失败",
                        )
                        return

                    items = extract_job_items(res.data)
                    if not items:
                        self.emit(
                            task_id,
                            "search_page",
                            f"「{kw}」第 {page} 页无更多结果",
                            processed=len(collected_job_ids),
                        )
                        break

                    page_new = 0
                    page_upd = 0
                    with SessionLocal() as db:
                        for raw_item in items:
                            if len(collected_job_ids) >= max_results:
                                break
                            try:
                                job, is_new = upsert_job_from_dict(db, raw_item)
                            except ValueError:
                                continue
                            if job.id not in seen_job_ids:
                                seen_job_ids.add(job.id)
                                collected_job_ids.append(job.id)
                            if is_new:
                                new_count += 1
                                page_new += 1
                            else:
                                updated_count += 1
                                page_upd += 1
                        db.commit()

                    self.emit(
                        task_id,
                        "search_page",
                        f"「{kw}」第 {page} 页完成：新增 {page_new} 条，更新 {page_upd} 条（累计 {len(collected_job_ids)}/{max_results}）",
                        payload={
                            "keyword": kw,
                            "page": page,
                            "page_new": page_new,
                            "page_updated": page_upd,
                        },
                        processed=len(collected_job_ids),
                    )

                    has_more = res.pagination.get("has_more") if res.pagination else None
                    if has_more is False:
                        break

            # 按需串行拉取岗位详情
            detail_ok = 0
            if req.fetch_details and collected_job_ids:
                self.emit(
                    task_id,
                    "detail_start",
                    f"开始逐条拉取 {len(collected_job_ids)} 个岗位的完整 JD 详情",
                )
                for idx, jid in enumerate(collected_job_ids, start=1):
                    if await self._wait_if_paused(task_id):
                        self.emit(
                            task_id,
                            "cancelled",
                            f"任务已取消，已拉取 {detail_ok} 条详情，岗位数据已全部保留",
                            level="warn",
                            task_status="cancelled",
                        )
                        return

                    if idx > 1:
                        wait_s = random.uniform(delay_range[0], delay_range[1])
                        if await self._sleep_interruptible(task_id, wait_s):
                            self.emit(
                                task_id,
                                "cancelled",
                                f"任务已取消，已拉取 {detail_ok} 条详情",
                                level="warn",
                                task_status="cancelled",
                            )
                            return

                    with SessionLocal() as db:
                        job = db.get(Job, jid)
                        if job is None or not job.security_id:
                            continue
                        sec_id = job.security_id
                        enc_id = job.encrypt_job_id or ""
                        lid = job.lid or ""
                        jtitle = job.title

                    d_res = await boss_adapter.detail(
                        sec_id, job_id=enc_id, lid=lid, delay_range=delay_range
                    )
                    if not d_res.ok:
                        if is_blocking_error(d_res.error_code):
                            self.emit(
                                task_id,
                                "detail_error",
                                f"详情拉取触发认证/风控保护已停止：{d_res.error_message or d_res.error_code}（已保留 {len(collected_job_ids)} 条岗位与 {detail_ok} 条详情）",
                                level="error",
                                payload={
                                    "error_code": d_res.error_code,
                                    "recovery_action": d_res.recovery_action,
                                },
                                task_status="failed",
                                error_code=d_res.error_code or "BOSS_DETAIL_BLOCKED",
                                error_message=d_res.error_message or "详情拉取受阻",
                            )
                            return
                        self.emit(
                            task_id,
                            "detail_skip",
                            f"跳过「{jtitle}」详情：{d_res.error_message or d_res.error_code}",
                            level="warn",
                        )
                        continue

                    with SessionLocal() as db:
                        job = db.get(Job, jid)
                        if job is not None:
                            merge_detail_into_job(db, job, d_res.data)
                            db.commit()
                            detail_ok += 1

                    self.emit(
                        task_id,
                        "detail_progress",
                        f"已更新详情 {detail_ok}/{len(collected_job_ids)}：{jtitle}",
                    )

            summary = f"搜索任务完成：共处理 {len(collected_job_ids)} 条岗位（新增 {new_count} / 更新 {updated_count}"
            if req.fetch_details:
                summary += f" / 详情 {detail_ok}"
            summary += "）"
            self.emit(
                task_id,
                "completed",
                summary,
                level="success",
                payload={
                    "total_collected": len(collected_job_ids),
                    "new_count": new_count,
                    "updated_count": updated_count,
                    "detail_ok": detail_ok,
                },
                task_status="completed",
                processed=len(collected_job_ids),
                total=len(collected_job_ids),
            )
        except Exception as exc:
            self.emit(
                task_id,
                "unexpected_error",
                f"任务执行异常：{exc.__class__.__name__}: {exc}",
                level="error",
                task_status="failed",
                error_code="TASK_EXCEPTION",
                error_message=str(exc),
            )
        finally:
            ctrl.resume_event.set()
            self._bg_tasks.pop(task_id, None)
            self._controls.pop(task_id, None)

    def control_task(self, task_id: int, action: str) -> dict[str, Any]:
        with SessionLocal() as db:
            task = db.get(SearchTask, task_id)
            if task is None:
                raise AppError(404, "TASK_NOT_FOUND", f"未找到任务记录 #{task_id}")
            if task.status in TERMINAL_STATUSES:
                raise AppError(
                    409,
                    "TASK_NOT_ACTIVE",
                    f"任务 #{task_id} 已处于终态（{task.status}），无法执行 {action}",
                )

        ctrl = self._controls.get(task_id)
        if ctrl is None:
            raise AppError(
                409, "TASK_NOT_RUNNING", f"任务 #{task_id} 当前不在活动执行中"
            )

        if action == "pause":
            ctrl.paused = True
            ctrl.resume_event.clear()
            return {"task_id": task_id, "action": "pause", "status": "pausing"}
        if action == "resume":
            ctrl.paused = False
            ctrl.resume_event.set()
            return {"task_id": task_id, "action": "resume", "status": "running"}
        if action == "cancel":
            ctrl.cancelled = True
            ctrl.paused = False
            ctrl.resume_event.set()
            return {"task_id": task_id, "action": "cancel", "status": "cancelling"}

        raise AppError(400, "INVALID_ACTION", f"不支持的控制指令：{action}")

    async def subscribe(self, task_id: int) -> AsyncIterator[str]:
        with SessionLocal() as db:
            task = db.get(SearchTask, task_id)
            if task is None:
                yield _format_sse(
                    "task_error",
                    {"task_id": task_id, "message": f"未找到任务 #{task_id}"},
                )
                return
            events = (
                db.execute(
                    select(TaskEvent)
                    .where(TaskEvent.task_id == task_id)
                    .order_by(asc(TaskEvent.id))
                )
                .scalars()
                .all()
            )
            history = [
                {
                    "id": e.id,
                    "task_id": e.task_id,
                    "step": e.step,
                    "level": e.level,
                    "message": e.message,
                    "payload": json.loads(e.payload_json or "{}"),
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                    "task_status": task.status,
                    "processed_count": task.processed_count,
                    "total_count": task.total_count,
                    "error_code": task.error_code,
                    "error_message": task.error_message,
                }
                for e in events
            ]
            current_status = task.status
            summary = {
                "task_id": task.id,
                "status": task.status,
                "processed_count": task.processed_count,
                "total_count": task.total_count,
                "error_code": task.error_code,
                "error_message": task.error_message,
            }

        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers.setdefault(task_id, set()).add(queue)
        seen_ids: set[int] = set()
        try:
            for item in history:
                seen_ids.add(item["id"])
                yield _format_sse("task_event", item)

            if current_status in TERMINAL_STATUSES:
                yield _format_sse("task_done", summary)
                return

            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                ev_id = ev.get("id")
                if isinstance(ev_id, int) and ev_id in seen_ids:
                    continue
                if isinstance(ev_id, int):
                    seen_ids.add(ev_id)
                yield _format_sse("task_event", ev)
                if ev.get("task_status") in TERMINAL_STATUSES:
                    yield _format_sse(
                        "task_done",
                        {
                            "task_id": task_id,
                            "status": ev.get("task_status"),
                            "processed_count": ev.get("processed_count"),
                            "total_count": ev.get("total_count"),
                            "error_code": ev.get("error_code"),
                            "error_message": ev.get("error_message"),
                        },
                    )
                    return
        finally:
            subs = self._subscribers.get(task_id)
            if subs is not None:
                subs.discard(queue)
                if not subs:
                    self._subscribers.pop(task_id, None)


task_manager = TaskManager()
