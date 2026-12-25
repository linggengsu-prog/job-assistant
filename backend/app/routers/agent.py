from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import (
    CapabilityPersona,
    Company,
    CompanyIntel,
    Job,
    JobAction,
    JobAnalysis,
    JobPersonaState,
    Resume,
    ResumeVersion,
    SearchTask,
    UserProfile,
)
from app.routers.analyses import serialize_analysis_row, upsert_analysis_item
from app.routers.companies import serialize_company_intel, upsert_company_intel
from app.routers.resume_versions import (
    create_resume_version_record,
    serialize_resume_version,
)
from app.routers.resumes import save_persona_record, serialize_persona, serialize_resume
from app.schemas import (
    AgentJobIngestBatch,
    AnalysisBatchIngest,
    CompanyIntelUpsert,
    PersonaUpsert,
    ResumeVersionCreate,
    ok_response,
)
from app.services.job_ingest import upsert_job_from_dict

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/pending")
def get_agent_pending(db: Session = Depends(get_db)) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    active_persona = db.execute(
        select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()

    resumes = db.execute(select(Resume).order_by(desc(Resume.updated_at))).scalars().all()
    resumes_without_persona = [
        serialize_resume(r, include_text=True) for r in resumes if not r.personas
    ]

    if active_persona is not None:
        pending_job_rows = (
            db.execute(
                select(Job)
                .join(JobPersonaState, JobPersonaState.job_id == Job.id)
                .options(joinedload(Job.company))
                .where(
                    JobPersonaState.persona_id == active_persona.id,
                    JobPersonaState.action_status == "pending_analysis",
                )
                .order_by(desc(Job.last_seen_at))
            )
            .unique()
            .scalars()
            .all()
        )
    else:
        pending_job_rows = (
            db.execute(
                select(Job)
                .join(JobAction, JobAction.job_id == Job.id)
                .options(joinedload(Job.company))
                .where(JobAction.status == "pending_analysis")
                .order_by(desc(Job.last_seen_at))
            )
            .unique()
            .scalars()
            .all()
        )
    pending_jobs = [
        {
            "id": j.id,
            "title": j.title,
            "company": j.company.name if j.company else "",
            "company_scale": j.company.scale if j.company else "",
            "company_industry": j.company.industry if j.company else "",
            "salary_raw": j.salary_raw,
            "city": j.city,
            "district": j.district,
            "education": j.education,
            "experience": j.experience,
            "welfare_tags": json.loads(j.welfare_tags_json or "[]"),
            "hr_active_status": j.hr_active_status,
            "jd_text": j.jd_text,
            "source_url": j.source_url,
            "content_hash": j.content_hash,
        }
        for j in pending_job_rows
    ]

    # 漏斗式待背调公司：显式申请 pending OR 关联 ≥ 70 分岗位且尚未完成背调
    pending_company_ids: set[int] = set()
    for row in db.execute(
        select(CompanyIntel.company_id).where(CompanyIntel.status == "pending")
    ).scalars():
        pending_company_ids.add(row)
    for row in db.execute(
        select(Job.company_id)
        .join(JobAnalysis, JobAnalysis.job_id == Job.id)
        .where(JobAnalysis.total_score >= 70.0, Job.company_id.is_not(None))
    ).scalars():
        if row is not None:
            pending_company_ids.add(row)

    pending_companies: list[dict[str, Any]] = []
    if pending_company_ids:
        comps = (
            db.execute(
                select(Company)
                .options(joinedload(Company.intel), joinedload(Company.jobs))
                .where(Company.id.in_(pending_company_ids))
            )
            .unique()
            .scalars()
            .all()
        )
        for c in comps:
            if c.intel is not None and c.intel.status == "completed":
                continue
            pending_companies.append(
                {
                    "company_id": c.id,
                    "company_name": c.name,
                    "scale": c.scale,
                    "industry": c.industry,
                    "stage": c.stage,
                    "status": c.intel.status if c.intel else "auto_high_match",
                    "job_titles": [j.title for j in c.jobs[:5]],
                }
            )

    resume_versions_count = len(
        db.execute(select(ResumeVersion.id)).scalars().all()
    )
    primary_resume = next((r for r in resumes if r.is_primary), resumes[0] if resumes else None)

    return ok_response(
        {
            "profile": {
                "education": profile.education if profile else "",
                "target_city": profile.target_city if profile else "",
                "current_role": profile.current_role if profile else "",
                "current_industry": profile.current_industry if profile else "",
                "salary_min": profile.salary_min if profile else 0,
                "salary_max": profile.salary_max if profile else 0,
                "preferences": profile.preferences if profile else "",
                "profile_version": profile.profile_version if profile else 1,
            },
            "active_persona": serialize_persona(active_persona) if active_persona else None,
            "primary_resume_id": primary_resume.id if primary_resume else None,
            "resume_versions_count": resume_versions_count,
            "resumes_without_persona": resumes_without_persona,
            "pending_jobs": pending_jobs,
            "pending_companies": pending_companies,
        }
    )


@router.post("/ingest/jobs")
def ingest_jobs(
    payload: AgentJobIngestBatch, db: Session = Depends(get_db)
) -> dict[str, Any]:
    new_count = 0
    updated_count = 0
    job_ids: list[int] = []
    for raw in payload.jobs:
        try:
            job, is_new = upsert_job_from_dict(db, raw, platform=payload.platform)
            job_ids.append(job.id)
            if is_new:
                new_count += 1
            else:
                updated_count += 1
        except ValueError:
            continue

    task = SearchTask(
        task_type="agent_ingest",
        status="completed",
        params_json=json.dumps({"count": len(payload.jobs)}, ensure_ascii=False),
        total_count=len(job_ids),
        processed_count=len(job_ids),
    )
    db.add(task)
    db.commit()
    return ok_response(
        {
            "ingested_count": len(job_ids),
            "new_count": new_count,
            "updated_count": updated_count,
            "job_ids": job_ids,
        }
    )


@router.post("/ingest/persona")
def ingest_persona(
    payload: PersonaUpsert, db: Session = Depends(get_db)
) -> dict[str, Any]:
    persona = save_persona_record(db, payload)
    return ok_response(serialize_persona(persona))


@router.post("/ingest/analyses")
def ingest_analyses(
    payload: AnalysisBatchIngest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    saved: list[JobAnalysis] = []
    for item in payload.items:
        saved.append(upsert_analysis_item(db, item, profile))
    db.commit()
    # 重新加载关联对象便于序列化
    ids = [a.id for a in saved]
    rows = (
        db.execute(
            select(JobAnalysis)
            .options(
                joinedload(JobAnalysis.job)
                .joinedload(Job.company)
                .joinedload(Company.intel)
            )
            .where(JobAnalysis.id.in_(ids))
        )
        .unique()
        .scalars()
        .all()
    )
    return ok_response([serialize_analysis_row(r) for r in rows])


@router.post("/ingest/company-intel")
def ingest_company_intel(
    payload: CompanyIntelUpsert, db: Session = Depends(get_db)
) -> dict[str, Any]:
    company, intel = upsert_company_intel(db, payload)
    return ok_response(serialize_company_intel(company, intel))


@router.post("/ingest/resume-version")
def ingest_resume_version(
    payload: ResumeVersionCreate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rv = create_resume_version_record(db, payload)
    return ok_response(serialize_resume_version(rv, include_diff=True))
