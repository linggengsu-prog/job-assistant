from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.errors import AppError
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    CompanyIntel,
    Job,
    JobAction,
    JobAnalysis,
    UserProfile,
)
from app.schemas import AnalysisIngestItem, AnalysisTriggerRequest, ok_response
from app.services.ai_engine import analyze_job_via_api, build_analysis_agent_prompt
from app.services.scoring import compute_weighted_score

router = APIRouter(tags=["analyses"])


def _safe_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def upsert_analysis_item(
    db: Session, item: AnalysisIngestItem, profile: UserProfile | None
) -> JobAnalysis:
    job = db.get(Job, item.job_id)
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位 #{item.job_id}")

    profile_version = profile.profile_version if profile else 1
    persona: CapabilityPersona | None = None
    if item.persona_id:
        persona = db.get(CapabilityPersona, item.persona_id)
    else:
        persona = db.execute(
            select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
        ).scalar_one_or_none()

    pid = persona.id if persona else 0
    pver = persona.persona_version if persona else 0
    pname = persona.name if persona else "基础求职档案"

    scored = compute_weighted_score(
        salary_score=item.salary_score,
        growth_score=item.growth_score,
        match_score=item.match_score,
        stability_score=item.stability_score,
        wlb_score=item.wlb_score,
        unknown_fields=item.unknown_fields,
        recommend_level=item.recommend_level,
    )

    existing = db.execute(
        select(JobAnalysis).where(
            JobAnalysis.job_id == job.id,
            JobAnalysis.content_hash == job.content_hash,
            JobAnalysis.profile_version == profile_version,
            JobAnalysis.persona_id == pid,
            JobAnalysis.persona_version == pver,
        )
    ).scalar_one_or_none()

    if existing is None:
        existing = JobAnalysis(
            job_id=job.id,
            content_hash=job.content_hash,
            profile_version=profile_version,
            persona_id=pid,
            persona_version=pver,
            persona_name=pname,
        )
        db.add(existing)

    existing.persona_name = pname
    existing.salary_score = scored["salary_score"]
    existing.growth_score = scored["growth_score"]
    existing.match_score = scored["match_score"]
    existing.stability_score = scored["stability_score"]
    existing.wlb_score = scored["wlb_score"]
    existing.total_score = scored["total_score"]
    existing.completeness_pct = scored["completeness_pct"]
    existing.recommend_level = scored["recommend_level"]
    existing.summary = item.summary.strip()
    existing.strengths_json = json.dumps(
        [x.strip() for x in item.strengths if x.strip()], ensure_ascii=False
    )
    existing.weaknesses_json = json.dumps(
        [x.strip() for x in item.weaknesses if x.strip()], ensure_ascii=False
    )
    existing.risks_json = json.dumps(
        [x.strip() for x in item.risks if x.strip()], ensure_ascii=False
    )
    existing.interview_questions_json = json.dumps(
        [x.strip() for x in item.interview_questions if x.strip()], ensure_ascii=False
    )
    existing.unknown_fields_json = json.dumps(
        scored["unknown_fields"], ensure_ascii=False
    )
    if item.work_content is not None:
        existing.work_content_json = json.dumps(
            item.work_content.model_dump(), ensure_ascii=False
        )
    if item.requirements_matrix:
        existing.requirements_matrix_json = json.dumps(
            [m.model_dump() for m in item.requirements_matrix], ensure_ascii=False
        )
    existing.source_engine = item.source_engine

    # 若此前在“待分析队列”中，完成后自动恢复为普通状态（保留收藏/忽略与备注）
    action = db.execute(
        select(JobAction).where(JobAction.job_id == job.id)
    ).scalar_one_or_none()
    if action is not None and action.status == "pending_analysis":
        action.status = "none"

    db.flush()
    return existing


def _safe_obj(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def serialize_analysis_row(a: JobAnalysis) -> dict[str, Any]:
    company = a.job.company if a.job else None
    intel = company.intel if company else None
    return {
        "id": a.id,
        "job_id": a.job_id,
        "job_title": a.job.title if a.job else "",
        "company_id": company.id if company else None,
        "company_name": company.name if company else "",
        "company_intel_status": intel.status if intel else "none",
        "company_verdict_light": intel.verdict_light if intel else None,
        "salary_raw": a.job.salary_raw if a.job else "",
        "city": a.job.city if a.job else "",
        "profile_version": a.profile_version,
        "persona_id": a.persona_id,
        "persona_name": a.persona_name or "基础求职档案",
        "salary_score": a.salary_score,
        "growth_score": a.growth_score,
        "match_score": a.match_score,
        "stability_score": a.stability_score,
        "wlb_score": a.wlb_score,
        "total_score": a.total_score,
        "completeness_pct": a.completeness_pct,
        "recommend_level": a.recommend_level,
        "summary": a.summary,
        "strengths": _safe_list(a.strengths_json),
        "weaknesses": _safe_list(a.weaknesses_json),
        "risks": _safe_list(a.risks_json),
        "interview_questions": _safe_list(a.interview_questions_json),
        "unknown_fields": _safe_list(a.unknown_fields_json),
        "work_content": _safe_obj(a.work_content_json, {}),
        "requirements_matrix": _safe_obj(a.requirements_matrix_json, []),
        "source_engine": a.source_engine,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


@router.get("/analyses")
def list_analyses(
    persona_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(JobAnalysis)
        .options(
            joinedload(JobAnalysis.job)
            .joinedload(Job.company)
            .joinedload(Company.intel)
        )
        .order_by(desc(JobAnalysis.total_score), desc(JobAnalysis.created_at))
    )
    if persona_id is not None:
        stmt = stmt.where(JobAnalysis.persona_id == persona_id)
    rows = db.execute(stmt.limit(limit)).unique().scalars().all()
    items = [serialize_analysis_row(a) for a in rows]
    return ok_response(items, meta={"total": len(items)})


@router.post("/analyses/trigger")
async def trigger_analyses(
    payload: AnalysisTriggerRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    app_settings = db.get(AppSettings, 1)
    profile_version = profile.profile_version if profile else 1

    persona: CapabilityPersona | None = None
    if payload.persona_id is not None:
        persona = db.get(CapabilityPersona, payload.persona_id)
        if persona is None:
            raise AppError(404, "PERSONA_NOT_FOUND", f"未找到优势画像 #{payload.persona_id}")
    else:
        persona = db.execute(
            select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
        ).scalar_one_or_none()

    pid = persona.id if persona else 0
    pver = persona.persona_version if persona else 0

    jobs = (
        db.execute(
            select(Job)
            .options(joinedload(Job.company))
            .where(Job.id.in_(payload.job_ids))
        )
        .unique()
        .scalars()
        .all()
    )
    if not jobs:
        raise AppError(404, "JOBS_NOT_FOUND", "未找到指定岗位记录")

    uncached: list[Job] = []
    skipped_cached_ids: list[int] = []
    for j in jobs:
        if not payload.force:
            cached = db.execute(
                select(JobAnalysis.id).where(
                    JobAnalysis.job_id == j.id,
                    JobAnalysis.content_hash == j.content_hash,
                    JobAnalysis.profile_version == profile_version,
                    JobAnalysis.persona_id == pid,
                    JobAnalysis.persona_version == pver,
                )
            ).scalar_one_or_none()
            if cached is not None:
                skipped_cached_ids.append(j.id)
                continue
        uncached.append(j)

    if app_settings is None or app_settings.ai_mode == "agent":
        for j in uncached:
            act = db.execute(
                select(JobAction).where(JobAction.job_id == j.id)
            ).scalar_one_or_none()
            if act is None:
                db.add(JobAction(job_id=j.id, status="pending_analysis", note=""))
            elif act.status == "none":
                act.status = "pending_analysis"
        db.commit()

        prompt = (
            build_analysis_agent_prompt(uncached, profile, persona)
            if uncached
            else "所选岗位在当前画像版本下均已有缓存分析结果，无需重复评估（如需重算请勾选强制重新分析）。"
        )
        return ok_response(
            {
                "mode": "agent",
                "persona_id": pid,
                "persona_name": persona.name if persona else "基础求职档案",
                "queued_job_ids": [j.id for j in uncached],
                "skipped_cached_ids": skipped_cached_ids,
                "agent_prompt": prompt,
                "created_count": 0,
            }
        )

    created_ids: list[int] = []
    for j in uncached:
        raw = await analyze_job_via_api(app_settings, j, profile, persona)
        item = AnalysisIngestItem(
            job_id=j.id,
            persona_id=pid or None,
            salary_score=raw.get("salary_score"),
            growth_score=raw.get("growth_score"),
            match_score=raw.get("match_score"),
            stability_score=raw.get("stability_score"),
            wlb_score=raw.get("wlb_score"),
            summary=str(raw.get("summary") or ""),
            strengths=raw.get("strengths") or [],
            weaknesses=raw.get("weaknesses") or [],
            risks=raw.get("risks") or [],
            interview_questions=raw.get("interview_questions") or [],
            unknown_fields=raw.get("unknown_fields") or [],
            source_engine=app_settings.ai_mode,  # type: ignore[arg-type]
        )
        record = upsert_analysis_item(db, item, profile)
        created_ids.append(record.id)
    db.commit()

    return ok_response(
        {
            "mode": app_settings.ai_mode,
            "persona_id": pid,
            "persona_name": persona.name if persona else "基础求职档案",
            "queued_job_ids": [j.id for j in uncached],
            "skipped_cached_ids": skipped_cached_ids,
            "agent_prompt": None,
            "created_count": len(created_ids),
        }
    )
