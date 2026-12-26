from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.adapters.boss_cli import boss_adapter, read_risk_lock_state
from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    DeliveryRecord,
    Job,
    JobAnalysis,
    Resume,
    ResumeVersion,
)
from app.routers.resume_versions import create_resume_version_record
from app.schemas import (
    DeliveryConfirmSendRequest,
    DeliveryPrepareRequest,
    DeliveryUpdateRequest,
    ResumeVersionCreate,
    ok_response,
)
from app.services.ai_engine import (
    build_default_greeting_message,
    build_local_tailor_draft,
)
from app.services.resume_exporter import materialize_version_files

router = APIRouter(prefix="/deliveries", tags=["deliveries"])

SENT_STATUSES = {"greeted", "chatting", "resume_sent", "interview", "offer"}


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _serialize_delivery(d: DeliveryRecord) -> dict[str, Any]:
    job = d.job
    rv = d.resume_version
    return {
        "id": d.id,
        "job_id": d.job_id,
        "job_title": job.title if job else "",
        "company_name": job.company.name if job and job.company else "",
        "salary_raw": job.salary_raw if job else "",
        "city": job.city if job else "",
        "district": job.district if job else "",
        "source_url": job.source_url if job else "",
        "has_boss_ids": bool(job and job.security_id and job.encrypt_job_id),
        "persona_id": d.persona_id,
        "resume_version_id": d.resume_version_id,
        "resume_version_name": rv.version_name if rv else "",
        "preserve_original_layout": bool(rv.preserve_original_layout) if rv else False,
        "status": d.status,
        "greeting_message": d.greeting_message,
        "attachment_docx_path": d.attachment_docx_path,
        "attachment_pdf_path": d.attachment_pdf_path,
        "has_docx_file": bool(
            d.attachment_docx_path and (settings.data_path / d.attachment_docx_path).is_file()
        ),
        "has_pdf_file": bool(
            d.attachment_pdf_path and (settings.data_path / d.attachment_pdf_path).is_file()
        ),
        "boss_greet_result": _safe_json(d.boss_greet_result_json, {}),
        "sent_at": d.sent_at.isoformat() if d.sent_at else None,
        "note": d.note,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }


def _load_delivery_full(db: Session, delivery_id: int) -> DeliveryRecord | None:
    return (
        db.execute(
            select(DeliveryRecord)
            .options(
                joinedload(DeliveryRecord.job).joinedload(Job.company).joinedload(Company.intel),
                joinedload(DeliveryRecord.resume_version).joinedload(ResumeVersion.base_resume),
            )
            .where(DeliveryRecord.id == delivery_id)
        )
        .unique()
        .scalar_one_or_none()
    )


def _get_or_create_version_for_job(
    db: Session, job: Job, resume_version_id: int | None
) -> ResumeVersion:
    if resume_version_id is not None:
        rv = (
            db.execute(
                select(ResumeVersion)
                .options(joinedload(ResumeVersion.base_resume))
                .where(ResumeVersion.id == resume_version_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if rv is None:
            raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{resume_version_id}")
        return rv

    existing = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume))
            .where(ResumeVersion.job_id == job.id)
            .order_by(desc(ResumeVersion.updated_at))
            .limit(1)
        )
        .unique()
        .scalar_one_or_none()
    )
    if existing is not None:
        return existing

    # 没有现成定制版时，自动基于主简历生成 1 份零编造本地对齐初稿
    resume = db.execute(
        select(Resume).where(Resume.is_primary.is_(True)).order_by(desc(Resume.updated_at)).limit(1)
    ).scalar_one_or_none()
    if resume is None:
        resume = db.execute(select(Resume).order_by(desc(Resume.updated_at)).limit(1)).scalar_one_or_none()
    if resume is None:
        raise AppError(404, "NO_RESUME_FOUND", "尚未上传通用简历，请先上传后再加入投递队列")

    persona = db.execute(
        select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()
    analysis = db.execute(
        select(JobAnalysis)
        .where(JobAnalysis.job_id == job.id)
        .order_by(desc(JobAnalysis.created_at))
        .limit(1)
    ).scalar_one_or_none()

    draft = build_local_tailor_draft(resume, job, analysis, persona)
    return create_resume_version_record(
        db,
        ResumeVersionCreate(
            base_resume_id=resume.id,
            job_id=job.id,
            persona_id=persona.id if persona else None,
            version_name=draft["version_name"],
            target_role=draft["target_role"],
            target_company=draft["target_company"],
            tailored_text=draft["tailored_text"],
            change_highlights=draft["change_highlights"],
            matched_keywords=draft["matched_keywords"],
            unmatched_gaps=draft["unmatched_gaps"],
            truthfulness_checklist=draft["truthfulness_checklist"],
            status="draft",
            source_engine="local_rule",
            note="加入投递队列时自动生成的本地对齐初稿（零编造）",
        ),
    )


@router.get("")
def list_deliveries(
    status: str | None = Query(default=None),
    job_id: int | None = Query(default=None),
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(DeliveryRecord)
        .options(
            joinedload(DeliveryRecord.job).joinedload(Job.company),
            joinedload(DeliveryRecord.resume_version),
        )
        .order_by(desc(DeliveryRecord.updated_at))
    )
    if job_id is not None:
        stmt = stmt.where(DeliveryRecord.job_id == job_id)
    if persona_id is not None:
        stmt = stmt.where(DeliveryRecord.persona_id == persona_id)
    all_rows = db.execute(stmt).unique().scalars().all()

    counts: dict[str, int] = {
        "total": len(all_rows),
        "pending_confirm": 0,
        "greeted": 0,
        "chatting": 0,
        "resume_sent": 0,
        "interview": 0,
        "offer": 0,
        "closed": 0,
        "failed": 0,
    }
    for row in all_rows:
        if row.status in counts:
            counts[row.status] += 1

    visible = (
        [r for r in all_rows if r.status == status]
        if status and status != "all"
        else all_rows
    )
    risk = (
        {
            "risk_locked": False,
            "locked_at": None,
            "reason": None,
            "platform_code": None,
            "unlock_command": "",
        }
        if settings.demo_mode
        else read_risk_lock_state()
    )
    return ok_response(
        {
            "items": [_serialize_delivery(r) for r in visible],
            "counts": counts,
            "risk_lock": risk,
            "greet_cooldown_remaining": boss_adapter.check_greet_cooldown(),
        }
    )


@router.post("/prepare")
def prepare_delivery(
    payload: DeliveryPrepareRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    job = (
        db.execute(
            select(Job)
            .options(joinedload(Job.company).joinedload(Company.intel))
            .where(Job.id == payload.job_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位 #{payload.job_id}")

    rv = _get_or_create_version_for_job(db, job, payload.resume_version_id)
    docx_rel, pdf_rel, layout_mode = materialize_version_files(rv, mask_pii=False)
    rv.exported_docx_path = docx_rel
    rv.exported_pdf_path = pdf_rel

    greeting = payload.greeting_message.strip() or build_default_greeting_message(
        job, rv, job.company.intel if job.company else None
    )

    already_sent = (
        db.execute(
            select(DeliveryRecord)
            .where(
                DeliveryRecord.job_id == job.id,
                DeliveryRecord.status.in_(SENT_STATUSES),
            )
            .limit(1)
        ).scalar_one_or_none()
        is not None
    )

    existing_pending = db.execute(
        select(DeliveryRecord)
        .where(
            DeliveryRecord.job_id == job.id,
            DeliveryRecord.status == "pending_confirm",
        )
        .order_by(desc(DeliveryRecord.updated_at))
        .limit(1)
    ).scalar_one_or_none()

    active_persona = db.execute(
        select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()

    if existing_pending is not None:
        existing_pending.resume_version_id = rv.id
        existing_pending.greeting_message = greeting
        existing_pending.attachment_docx_path = docx_rel
        existing_pending.attachment_pdf_path = pdf_rel
        record = existing_pending
    else:
        record = DeliveryRecord(
            job_id=job.id,
            persona_id=active_persona.id if active_persona else rv.persona_id,
            resume_version_id=rv.id,
            status="pending_confirm",
            greeting_message=greeting,
            attachment_docx_path=docx_rel,
            attachment_pdf_path=pdf_rel,
        )
        db.add(record)

    db.commit()
    loaded = _load_delivery_full(db, record.id)
    assert loaded is not None
    return ok_response(
        {
            "delivery": _serialize_delivery(loaded),
            "layout_mode": layout_mode,
            "already_delivered_warning": already_sent,
        }
    )


@router.put("/{delivery_id}")
def update_delivery(
    delivery_id: int, payload: DeliveryUpdateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    record = _load_delivery_full(db, delivery_id)
    if record is None:
        raise AppError(404, "DELIVERY_NOT_FOUND", f"未找到投递记录 #{delivery_id}")

    if payload.greeting_message is not None:
        record.greeting_message = payload.greeting_message.strip()
    if payload.status is not None:
        record.status = payload.status
    if payload.note is not None:
        record.note = payload.note.strip()
    if payload.resume_version_id is not None and payload.resume_version_id != record.resume_version_id:
        rv = (
            db.execute(
                select(ResumeVersion)
                .options(joinedload(ResumeVersion.base_resume))
                .where(ResumeVersion.id == payload.resume_version_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if rv is None:
            raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{payload.resume_version_id}")
        docx_rel, pdf_rel, _mode = materialize_version_files(rv, mask_pii=False)
        rv.exported_docx_path = docx_rel
        rv.exported_pdf_path = pdf_rel
        record.resume_version_id = rv.id
        record.attachment_docx_path = docx_rel
        record.attachment_pdf_path = pdf_rel

    db.commit()
    refreshed = _load_delivery_full(db, delivery_id)
    assert refreshed is not None
    return ok_response(_serialize_delivery(refreshed))


@router.post("/{delivery_id}/confirm-send")
async def confirm_send_delivery(
    delivery_id: int,
    payload: DeliveryConfirmSendRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = _load_delivery_full(db, delivery_id)
    if record is None:
        raise AppError(404, "DELIVERY_NOT_FOUND", f"未找到投递记录 #{delivery_id}")

    job = record.job
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", "关联岗位不存在")

    # 1. 只读风控锁闸门（云端 Demo 模式模拟发送，不读取本机风控锁）
    if not settings.demo_mode:
        risk = read_risk_lock_state()
        if risk.get("risk_locked"):
            raise AppError(
                423,
                "RISK_LOCKED",
                "检测到 BOSS 环境风险锁未解除，已拦截本次发送；可先点「打开已登录 BOSS 页面」手动沟通或解锁后再试。",
                details=risk,
            )

    # 2. 防重复投递幂等闸门
    if not payload.force_resend:
        dup = db.execute(
            select(DeliveryRecord)
            .where(
                DeliveryRecord.job_id == job.id,
                DeliveryRecord.status.in_(SENT_STATUSES),
            )
            .limit(1)
        ).scalar_one_or_none()
        if dup is not None:
            raise AppError(
                409,
                "ALREADY_DELIVERED",
                f"该岗位此前已发起沟通/投递（记录 #{dup.id}，状态 {dup.status}），已自动拦截防重复打招呼；如确需再次沟通请勾选强制重发。",
            )

    if not job.security_id or not job.encrypt_job_id:
        raise AppError(
            400,
            "MISSING_BOSS_JOB_IDS",
            "该岗位缺少 BOSS security_id/encrypt_job_id（可能是手工粘贴收录），请点击「打开已登录 BOSS 页面」手动点立即沟通并上传右侧定制简历附件。",
        )

    msg = (
        payload.greeting_message.strip()
        if payload.greeting_message is not None
        else (record.greeting_message or "").strip()
    )
    record.greeting_message = msg

    if settings.demo_mode:
        record.status = "greeted"
        record.sent_at = datetime.now(timezone.utc)
        record.boss_greet_result_json = json.dumps(
            {"ok": True, "demo_simulated": True, "command": "demo_simulate_greet"},
            ensure_ascii=False,
        )
        if record.resume_version is not None:
            record.resume_version.status = "ready"
        db.commit()
        refreshed = _load_delivery_full(db, delivery_id)
        assert refreshed is not None
        return ok_response(
            {
                "sent": True,
                "demo_simulated": True,
                "message": "在线演示模式：已模拟发送定制打招呼，不会触碰任何真实招聘平台！你现在可以体验推进「沟通中 / 已发简历 / 面试中」阶段或下载 Word/PDF 附件。",
                "delivery": _serialize_delivery(refreshed),
            }
        )

    app_settings = db.get(AppSettings, 1)
    prefer_cdp = bool(app_settings.prefer_cdp_browser) if app_settings else True
    cdp_url = (app_settings.cdp_url if app_settings else "") or "http://127.0.0.1:9222"

    res = await boss_adapter.greet(
        job.security_id,
        job.encrypt_job_id,
        message=msg,
        prefer_cdp=prefer_cdp,
        cdp_url=cdp_url,
    )
    record.boss_greet_result_json = json.dumps(
        {
            "ok": res.ok,
            "error_code": res.error_code,
            "error_message": res.error_message,
            "recovery_action": res.recovery_action,
            "command": res.command,
        },
        ensure_ascii=False,
    )

    if res.ok:
        record.status = "greeted"
        record.sent_at = datetime.now(timezone.utc)
        if record.resume_version is not None:
            record.resume_version.status = "ready"
        db.commit()
        refreshed = _load_delivery_full(db, delivery_id)
        assert refreshed is not None
        return ok_response(
            {
                "sent": True,
                "message": "已成功向 BOSS 招聘者发送定制打招呼消息！对方回复后可一键打开简历文件夹发送定制附件。",
                "delivery": _serialize_delivery(refreshed),
            }
        )

    if res.error_code == "GREET_COOLDOWN":
        db.commit()
        raise AppError(429, "GREET_COOLDOWN", res.error_message or "发送过快，请稍后再试")
    if res.error_code == "RISK_LOCKED":
        db.commit()
        raise AppError(423, "RISK_LOCKED", res.error_message or "环境风险锁未解除")

    record.status = "failed"
    db.commit()
    refreshed = _load_delivery_full(db, delivery_id)
    assert refreshed is not None
    return ok_response(
        {
            "sent": False,
            "message": res.error_message or "发送失败，请检查登录态或手动在 BOSS 页面沟通。",
            "error_code": res.error_code,
            "recovery_action": res.recovery_action,
            "delivery": _serialize_delivery(refreshed),
        }
    )


@router.post("/{delivery_id}/open-folder")
def open_delivery_folder(
    delivery_id: int,
    file_type: str = Query(default="pdf"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if settings.demo_mode:
        return ok_response(
            {
                "opened": False,
                "demo_mode": True,
                "message": "云端演示环境不支持打开本机资源管理器，请直接点击旁边的「PDF / Word」按钮下载体验。",
            }
        )
    record = db.get(DeliveryRecord, delivery_id)
    if record is None:
        raise AppError(404, "DELIVERY_NOT_FOUND", f"未找到投递记录 #{delivery_id}")

    rel = (
        record.attachment_docx_path
        if file_type.lower() == "docx"
        else (record.attachment_pdf_path or record.attachment_docx_path)
    )
    exports_root = settings.tailored_exports_dir.resolve()
    target = (settings.data_path / rel).resolve() if rel else exports_root
    try:
        target.relative_to(exports_root)
    except ValueError as exc:
        raise AppError(403, "INVALID_FILE_PATH", "文件路径超出安全导出目录") from exc

    if target.is_file():
        subprocess.Popen(["explorer.exe", f"/select,{target}"])
        return ok_response({"opened": True, "path": str(target)})
    subprocess.Popen(["explorer.exe", str(exports_root)])
    return ok_response({"opened": True, "path": str(exports_root)})


@router.delete("/{delivery_id}")
def delete_delivery(delivery_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    record = db.get(DeliveryRecord, delivery_id)
    if record is None:
        raise AppError(404, "DELIVERY_NOT_FOUND", f"未找到投递记录 #{delivery_id}")
    db.delete(record)
    db.commit()
    return ok_response({"deleted_id": delivery_id})
