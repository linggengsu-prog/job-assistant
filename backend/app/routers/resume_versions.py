from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.errors import AppError
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    Job,
    JobAnalysis,
    Resume,
    ResumeVersion,
)
from app.schemas import (
    MergeKeywordsRequest,
    ResumeVersionCreate,
    ResumeVersionTailorRequest,
    ResumeVersionUpdate,
    ok_response,
)
from app.services.ai_engine import (
    build_local_tailor_draft,
    build_resume_tailor_agent_prompt,
    tailor_resume_via_api,
)
from app.services.docx_inplace import derive_docx_patches_from_text
from app.services.job_discovery import discover_similar_job_families
from app.services.resume_diff import audit_truthfulness, compute_resume_diff
from app.services.resume_exporter import (
    render_resume_html,
    render_version_docx,
    render_version_pdf,
)

router = APIRouter(tags=["resume-versions"])


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _get_active_persona(db: Session, persona_id: int | None = None) -> CapabilityPersona | None:
    if persona_id is not None:
        return db.get(CapabilityPersona, persona_id)
    return db.execute(
        select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()


def _get_primary_resume(db: Session, base_resume_id: int | None = None) -> Resume:
    if base_resume_id is not None:
        row = db.get(Resume, base_resume_id)
        if row is None:
            raise AppError(404, "RESUME_NOT_FOUND", f"未找到基础简历 #{base_resume_id}")
        return row
    row = db.execute(
        select(Resume).where(Resume.is_primary.is_(True)).order_by(desc(Resume.updated_at)).limit(1)
    ).scalar_one_or_none()
    if row is None:
        row = db.execute(select(Resume).order_by(desc(Resume.updated_at)).limit(1)).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NO_RESUME_FOUND", "尚未上传任何基础简历，请先在「画像与分析」上传原版简历。")
    return row


def _get_latest_analysis(
    db: Session, job_id: int, persona_id: int | None
) -> JobAnalysis | None:
    q = select(JobAnalysis).where(JobAnalysis.job_id == job_id)
    if persona_id is not None:
        row = db.execute(
            q.where(JobAnalysis.persona_id == persona_id)
            .order_by(desc(JobAnalysis.created_at))
            .limit(1)
        ).scalar_one_or_none()
        if row is not None:
            return row
    return db.execute(q.order_by(desc(JobAnalysis.created_at)).limit(1)).scalar_one_or_none()


def _safe_filename(name: str, ext: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n]+', "_", (name or "定制简历").strip())
    cleaned = cleaned[:60] or "定制简历"
    return f"{cleaned}.{ext}"


def _build_content_disposition(filename: str, fallback: str) -> str:
    encoded = quote(filename, safe="")
    return f'attachment; filename="{fallback}"; filename*=UTF-8\'\'{encoded}'


def serialize_resume_version(
    rv: ResumeVersion, *, include_diff: bool = False
) -> dict[str, Any]:
    base_text = rv.base_resume.raw_text if rv.base_resume else ""
    base_has_docx = bool(
        rv.base_resume
        and (rv.base_resume.original_file_path or "").strip()
        and (rv.base_resume.original_file_ext or "").lower() == "docx"
    )
    diff_data = compute_resume_diff(base_text, rv.tailored_text)
    truth_audit = audit_truthfulness(base_text, rv.tailored_text)

    data: dict[str, Any] = {
        "id": rv.id,
        "base_resume_id": rv.base_resume_id,
        "base_resume_name": rv.base_resume.name if rv.base_resume else "",
        "persona_id": rv.persona_id,
        "job_id": rv.job_id,
        "job_title": rv.job.title if rv.job else rv.target_role,
        "version_name": rv.version_name,
        "target_role": rv.target_role,
        "target_company": rv.target_company,
        "tailored_text": rv.tailored_text,
        "change_highlights": _safe_json(rv.change_highlights_json, []),
        "matched_keywords": _safe_json(rv.matched_keywords_json, []),
        "unmatched_gaps": _safe_json(rv.unmatched_gaps_json, []),
        "truthfulness_checklist": _safe_json(rv.truthfulness_checklist_json, []),
        "docx_patches": _safe_json(rv.docx_patches_json, []),
        "preserve_original_layout": bool(rv.preserve_original_layout),
        "has_original_docx": base_has_docx,
        "exported_docx_path": rv.exported_docx_path or "",
        "exported_pdf_path": rv.exported_pdf_path or "",
        "status": rv.status,
        "source_engine": rv.source_engine,
        "note": rv.note,
        "diff_stats": diff_data["stats"],
        "truthfulness_audit": truth_audit,
        "created_at": rv.created_at.isoformat() if rv.created_at else None,
        "updated_at": rv.updated_at.isoformat() if rv.updated_at else None,
    }
    if include_diff:
        data["base_text"] = base_text
        data["diff"] = diff_data
    return data


def create_resume_version_record(
    db: Session, payload: ResumeVersionCreate
) -> ResumeVersion:
    resume = db.get(Resume, payload.base_resume_id)
    if resume is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到基础简历 #{payload.base_resume_id}")
    job: Job | None = None
    if payload.job_id is not None:
        job = db.execute(
            select(Job).options(joinedload(Job.company)).where(Job.id == payload.job_id)
        ).unique().scalar_one_or_none()
        if job is None:
            raise AppError(404, "JOB_NOT_FOUND", f"未找到目标岗位 #{payload.job_id}")

    target_role = (payload.target_role or (job.title if job else "")).strip()[:160]
    target_company = (
        payload.target_company
        or (job.company.name if job and job.company else "")
    ).strip()[:160]

    base_has_docx = bool(
        (resume.original_file_path or "").strip()
        and (resume.original_file_ext or "").lower() == "docx"
    )
    preserve_flag = (
        payload.preserve_original_layout
        if payload.preserve_original_layout is not None
        else base_has_docx
    )
    patches_list = [p.model_dump() for p in payload.docx_patches]
    if base_has_docx and not patches_list:
        slots = _safe_json(resume.docx_slots_json, [])
        if isinstance(slots, list) and slots:
            patches_list = derive_docx_patches_from_text(
                slots, resume.raw_text or "", payload.tailored_text.strip()
            )

    rv = ResumeVersion(
        base_resume_id=payload.base_resume_id,
        persona_id=payload.persona_id,
        job_id=payload.job_id,
        version_name=payload.version_name.strip(),
        target_role=target_role,
        target_company=target_company,
        tailored_text=payload.tailored_text.strip(),
        change_highlights_json=json.dumps(
            [h.model_dump() for h in payload.change_highlights], ensure_ascii=False
        ),
        matched_keywords_json=json.dumps(
            [k.strip() for k in payload.matched_keywords if k.strip()], ensure_ascii=False
        ),
        unmatched_gaps_json=json.dumps(
            [g.strip() for g in payload.unmatched_gaps if g.strip()], ensure_ascii=False
        ),
        truthfulness_checklist_json=json.dumps(
            [c.strip() for c in payload.truthfulness_checklist if c.strip()],
            ensure_ascii=False,
        ),
        docx_patches_json=json.dumps(patches_list, ensure_ascii=False),
        preserve_original_layout=bool(preserve_flag),
        status=payload.status,
        source_engine=payload.source_engine,
        note=payload.note.strip(),
    )
    db.add(rv)
    db.commit()
    loaded = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume), joinedload(ResumeVersion.job))
            .where(ResumeVersion.id == rv.id)
        )
        .unique()
        .scalar_one()
    )
    return loaded


@router.get("/resume-versions")
def list_resume_versions(
    base_resume_id: int | None = Query(default=None),
    job_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(ResumeVersion)
        .options(joinedload(ResumeVersion.base_resume), joinedload(ResumeVersion.job))
        .order_by(desc(ResumeVersion.updated_at))
    )
    if base_resume_id is not None:
        stmt = stmt.where(ResumeVersion.base_resume_id == base_resume_id)
    if job_id is not None:
        stmt = stmt.where(ResumeVersion.job_id == job_id)
    if status and status != "all":
        stmt = stmt.where(ResumeVersion.status == status)
    rows = db.execute(stmt).unique().scalars().all()
    return ok_response([serialize_resume_version(r, include_diff=False) for r in rows])


@router.get("/resume-versions/context/{job_id}")
def get_tailor_context(
    job_id: int,
    base_resume_id: int | None = Query(default=None),
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = (
        db.execute(
            select(Job)
            .options(joinedload(Job.company).joinedload(Company.intel))
            .where(Job.id == job_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位 #{job_id}")
    resume = _get_primary_resume(db, base_resume_id)
    persona = _get_active_persona(db, persona_id)
    analysis = _get_latest_analysis(db, job.id, persona.id if persona else None)

    return ok_response(
        {
            "base_resume": {
                "id": resume.id,
                "name": resume.name,
                "raw_text": resume.raw_text,
                "has_original_docx": bool(
                    (resume.original_file_path or "").strip()
                    and (resume.original_file_ext or "").lower() == "docx"
                ),
                "docx_slots": _safe_json(resume.docx_slots_json, []),
            },
            "job": {
                "id": job.id,
                "title": job.title,
                "company_name": job.company.name if job.company else "",
                "company_industry": job.company.industry if job.company else "",
                "company_scale": job.company.scale if job.company else "",
                "salary_raw": job.salary_raw,
                "city": job.city,
                "district": job.district,
                "education": job.education,
                "experience": job.experience,
                "welfare_tags": _safe_json(job.welfare_tags_json, []),
                "jd_text": job.jd_text,
                "source_url": job.source_url,
            },
            "persona": (
                {
                    "id": persona.id,
                    "name": persona.name,
                    "positioning_summary": persona.positioning_summary,
                    "core_strengths": _safe_json(persona.core_strengths_json, []),
                }
                if persona
                else None
            ),
            "analysis": (
                {
                    "id": analysis.id,
                    "total_score": analysis.total_score,
                    "recommend_level": analysis.recommend_level,
                    "summary": analysis.summary,
                    "strengths": _safe_json(analysis.strengths_json, []),
                    "weaknesses": _safe_json(analysis.weaknesses_json, []),
                    "requirements_matrix": _safe_json(
                        analysis.requirements_matrix_json, []
                    ),
                }
                if analysis
                else None
            ),
        }
    )


@router.get("/resume-versions/{version_id}")
def get_resume_version(
    version_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rv = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume), joinedload(ResumeVersion.job))
            .where(ResumeVersion.id == version_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    return ok_response(serialize_resume_version(rv, include_diff=True))


@router.post("/resume-versions")
def create_resume_version(
    payload: ResumeVersionCreate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rv = create_resume_version_record(db, payload)
    return ok_response(serialize_resume_version(rv, include_diff=True))


@router.post("/resume-versions/tailor")
async def tailor_resume(
    payload: ResumeVersionTailorRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    job = (
        db.execute(
            select(Job).options(joinedload(Job.company)).where(Job.id == payload.job_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到目标岗位 #{payload.job_id}")

    resume = _get_primary_resume(db, payload.base_resume_id)
    persona = _get_active_persona(db, payload.persona_id)
    analysis = _get_latest_analysis(db, job.id, persona.id if persona else None)
    app_settings = db.get(AppSettings, 1)
    agent_prompt = build_resume_tailor_agent_prompt(resume, job, analysis, persona)

    if payload.create_local_draft:
        draft = build_local_tailor_draft(resume, job, analysis, persona)
        rv_payload = ResumeVersionCreate(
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
            note="纯本地规则生成（零编造）：已按 JD 关键词重排要点顺序，可继续微调或让 Agent 深度精改。",
        )
        rv = create_resume_version_record(db, rv_payload)
        serialized = serialize_resume_version(rv, include_diff=True)
        return ok_response(
            {
                "mode": "local_rule",
                "agent_prompt": agent_prompt,
                "version": serialized,
                "diff": serialized["diff"],
                "truthfulness_audit": serialized["truthfulness_audit"],
            }
        )

    if app_settings is None or app_settings.ai_mode == "agent":
        preview_draft = build_local_tailor_draft(resume, job, analysis, persona)
        return ok_response(
            {
                "mode": "agent",
                "base_resume_id": resume.id,
                "base_resume_name": resume.name,
                "job_id": job.id,
                "job_title": job.title,
                "company_name": job.company.name if job.company else "",
                "suggested_matched_keywords": preview_draft["matched_keywords"],
                "suggested_unmatched_gaps": preview_draft["unmatched_gaps"],
                "agent_prompt": agent_prompt,
                "version": None,
            }
        )

    llm_data = await tailor_resume_via_api(app_settings, resume, job, analysis, persona)
    company_name = job.company.name if job.company else "目标公司"
    tailored_text = str(llm_data.get("tailored_text") or "").strip()
    if len(tailored_text) < 20:
        raise AppError(502, "LLM_EMPTY_RESUME", "外部模型未返回有效的定制简历正文")

    rv_payload = ResumeVersionCreate(
        base_resume_id=resume.id,
        job_id=job.id,
        persona_id=persona.id if persona else None,
        version_name=str(
            llm_data.get("version_name") or f"{company_name} · {job.title}（AI 定制版）"
        )[:180],
        target_role=job.title[:160],
        target_company=company_name[:160],
        tailored_text=tailored_text,
        change_highlights=llm_data.get("change_highlights") or [],
        matched_keywords=llm_data.get("matched_keywords") or [],
        unmatched_gaps=llm_data.get("unmatched_gaps") or [],
        truthfulness_checklist=llm_data.get("truthfulness_checklist") or [],
        status="draft",
        source_engine=app_settings.ai_mode,  # type: ignore[arg-type]
    )
    rv = create_resume_version_record(db, rv_payload)
    serialized = serialize_resume_version(rv, include_diff=True)
    return ok_response(
        {
            "mode": app_settings.ai_mode,
            "agent_prompt": None,
            "version": serialized,
            "diff": serialized["diff"],
            "truthfulness_audit": serialized["truthfulness_audit"],
        }
    )


@router.put("/resume-versions/{version_id}")
def update_resume_version(
    version_id: int, payload: ResumeVersionUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rv = db.get(ResumeVersion, version_id)
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    rv.version_name = payload.version_name.strip()
    rv.target_role = payload.target_role.strip()
    rv.target_company = payload.target_company.strip()
    rv.tailored_text = payload.tailored_text.strip()
    rv.status = payload.status
    rv.note = payload.note.strip()
    if payload.change_highlights is not None:
        rv.change_highlights_json = json.dumps(
            [h.model_dump() for h in payload.change_highlights], ensure_ascii=False
        )
    if payload.matched_keywords is not None:
        rv.matched_keywords_json = json.dumps(
            [k.strip() for k in payload.matched_keywords if k.strip()], ensure_ascii=False
        )
    if payload.unmatched_gaps is not None:
        rv.unmatched_gaps_json = json.dumps(
            [g.strip() for g in payload.unmatched_gaps if g.strip()], ensure_ascii=False
        )
    if payload.truthfulness_checklist is not None:
        rv.truthfulness_checklist_json = json.dumps(
            [c.strip() for c in payload.truthfulness_checklist if c.strip()],
            ensure_ascii=False,
        )
    if payload.preserve_original_layout is not None:
        rv.preserve_original_layout = payload.preserve_original_layout
    if payload.docx_patches is not None:
        rv.docx_patches_json = json.dumps(
            [p.model_dump() for p in payload.docx_patches], ensure_ascii=False
        )
    else:
        base_resume = db.get(Resume, rv.base_resume_id)
        if base_resume and (base_resume.original_file_ext or "").lower() == "docx":
            slots = _safe_json(base_resume.docx_slots_json, [])
            if isinstance(slots, list) and slots:
                auto_patches = derive_docx_patches_from_text(
                    slots, base_resume.raw_text or "", rv.tailored_text
                )
                rv.docx_patches_json = json.dumps(auto_patches, ensure_ascii=False)
                rv.preserve_original_layout = True
    db.commit()
    loaded = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume), joinedload(ResumeVersion.job))
            .where(ResumeVersion.id == rv.id)
        )
        .unique()
        .scalar_one()
    )
    return ok_response(serialize_resume_version(loaded, include_diff=True))


@router.delete("/resume-versions/{version_id}")
def delete_resume_version(
    version_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rv = db.get(ResumeVersion, version_id)
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    db.delete(rv)
    db.commit()
    return ok_response({"deleted_id": version_id})


@router.get("/resume-versions/{version_id}/preview-html", response_class=HTMLResponse)
def preview_resume_version_html(
    version_id: int,
    mask_pii: int = Query(default=0),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    rv = db.get(ResumeVersion, version_id)
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    html_doc = render_resume_html(
        rv.tailored_text, mask_pii=bool(mask_pii), title=rv.version_name
    )
    return HTMLResponse(content=html_doc)


@router.get("/resume-versions/{version_id}/export/docx")
def export_resume_version_docx(
    version_id: int,
    mask_pii: int = Query(default=0),
    db: Session = Depends(get_db),
) -> Response:
    rv = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume))
            .where(ResumeVersion.id == version_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    data, layout_mode = render_version_docx(rv, mask_pii=bool(mask_pii))
    suffix = "_脱敏版" if mask_pii else ""
    filename = _safe_filename(f"{rv.version_name}{suffix}", "docx")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": _build_content_disposition(
                filename, f"resume_{rv.id}.docx"
            ),
            "X-Layout-Mode": layout_mode,
        },
    )


@router.get("/resume-versions/{version_id}/export/pdf")
def export_resume_version_pdf(
    version_id: int,
    mask_pii: int = Query(default=0),
    db: Session = Depends(get_db),
) -> Response:
    rv = (
        db.execute(
            select(ResumeVersion)
            .options(joinedload(ResumeVersion.base_resume))
            .where(ResumeVersion.id == version_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if rv is None:
        raise AppError(404, "RESUME_VERSION_NOT_FOUND", f"未找到定制简历版本 #{version_id}")
    data, layout_mode = render_version_pdf(rv, mask_pii=bool(mask_pii))
    suffix = "_脱敏版" if mask_pii else ""
    filename = _safe_filename(f"{rv.version_name}{suffix}", "pdf")
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": _build_content_disposition(
                filename, f"resume_{rv.id}.pdf"
            ),
            "X-Layout-Mode": layout_mode,
        },
    )


@router.get("/discovery/similar-jobs")
def get_similar_jobs_discovery(
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    persona = _get_active_persona(db, persona_id)
    return ok_response(discover_similar_job_families(db, persona))


@router.post("/discovery/apply-keywords")
def apply_discovery_keywords(
    payload: MergeKeywordsRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    cleaned = []
    seen_low: set[str] = set()
    for kw in payload.keywords:
        c = kw.strip()
        if c and c.lower() not in seen_low:
            cleaned.append(c)
            seen_low.add(c.lower())
    if not cleaned:
        raise AppError(400, "EMPTY_KEYWORDS", "请至少选择一个有效关键词")

    added_to_persona: list[str] = []
    added_to_auto_collect: list[str] = []

    if payload.target in ("persona", "both"):
        persona = _get_active_persona(db)
        if persona is not None:
            cur = _safe_json(persona.recommended_keywords_json, [])
            cur_low = {str(x).strip().lower() for x in cur if x}
            for kw in cleaned:
                if kw.lower() not in cur_low:
                    cur.append(kw)
                    cur_low.add(kw.lower())
                    added_to_persona.append(kw)
            persona.recommended_keywords_json = json.dumps(cur, ensure_ascii=False)

    if payload.target in ("auto_collect", "both"):
        app_settings = db.get(AppSettings, 1)
        if app_settings is not None:
            cur_auto = _safe_json(app_settings.auto_collect_keywords_json, [])
            # 若此前留空（沿用画像词），先把画像当前词作为基底，避免只剩新增的几个词
            if not cur_auto:
                persona = _get_active_persona(db)
                if persona is not None:
                    cur_auto = list(_safe_json(persona.recommended_keywords_json, []))
            cur_auto_low = {str(x).strip().lower() for x in cur_auto if x}
            for kw in cleaned:
                if kw.lower() not in cur_auto_low:
                    cur_auto.append(kw)
                    cur_auto_low.add(kw.lower())
                    added_to_auto_collect.append(kw)
            app_settings.auto_collect_keywords_json = json.dumps(
                cur_auto[:20], ensure_ascii=False
            )

    db.commit()
    return ok_response(
        {
            "added_to_persona": added_to_persona,
            "added_to_auto_collect": added_to_auto_collect,
            "requested_keywords": cleaned,
        }
    )
