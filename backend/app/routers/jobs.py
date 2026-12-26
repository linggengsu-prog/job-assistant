from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, joinedload

from app.adapters.boss_cli import boss_adapter
from app.db import get_db
from app.errors import AppError
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    CompanyIntel,
    DeliveryRecord,
    Job,
    JobAction,
    JobAnalysis,
    JobPersonaState,
    UserProfile,
)
from app.schemas import (
    BossListPasteRequest,
    BossPastePageRequest,
    BossSearchRequest,
    JobActionUpdate,
    JobJdUpdate,
    JobScreenUpdate,
    ok_response,
)
from app.services.batch_ingest import (
    build_csv_template_bytes,
    ingest_batch_job_dicts,
    parse_boss_list_page,
    parse_spreadsheet_jobs,
)
from app.services.job_ingest import (
    compute_content_hash,
    merge_detail_into_job,
    parse_salary_range,
    upsert_job_from_dict,
)
from app.services.page_parser import dedupe_welfare_tags, parse_boss_page_text
from app.services.screening import (
    ensure_persona_states,
    evaluate_job_screening,
    get_active_persona,
    rescreen_all_jobs,
    sync_job_persona_state,
)
from app.services.task_runner import task_manager

router = APIRouter(tags=["jobs"])


def _safe_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _safe_obj(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _serialize_analysis(a: JobAnalysis | None) -> dict[str, Any] | None:
    if a is None:
        return None
    return {
        "id": a.id,
        "total_score": a.total_score,
        "completeness_pct": a.completeness_pct,
        "recommend_level": a.recommend_level,
        "persona_id": a.persona_id,
        "persona_name": a.persona_name or "基础求职档案",
        "salary_score": a.salary_score,
        "growth_score": a.growth_score,
        "match_score": a.match_score,
        "stability_score": a.stability_score,
        "wlb_score": a.wlb_score,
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


def _serialize_job(
    job: Job,
    include_detail: bool = False,
    persona_state: JobPersonaState | None = None,
    active_persona_id: int | None = None,
) -> dict[str, Any]:
    scoped_analyses = (
        [a for a in job.analyses if a.persona_id == active_persona_id]
        if active_persona_id is not None
        else list(job.analyses)
    )
    latest = max(scoped_analyses, key=lambda x: x.created_at) if scoped_analyses else None

    if persona_state is not None:
        eff_action_status = persona_state.action_status or "none"
        eff_action_note = persona_state.action_note or ""
        eff_screen_status = persona_state.screen_status or "qualified"
        eff_filter_reasons = _safe_list(persona_state.filter_reasons_json)
    else:
        eff_action_status = job.action.status if job.action else "none"
        eff_action_note = job.action.note if job.action else ""
        eff_screen_status = job.screen_status or "qualified"
        eff_filter_reasons = _safe_list(job.filter_reasons_json)

    item: dict[str, Any] = {
        "id": job.id,
        "platform": job.platform,
        "encrypt_job_id": job.encrypt_job_id,
        "security_id": job.security_id,
        "title": job.title,
        "company": {
            "id": job.company.id,
            "name": job.company.name,
            "scale": job.company.scale,
            "industry": job.company.industry,
            "stage": job.company.stage,
            "info_source": job.company.info_source,
            "intel_status": job.company.intel.status if job.company.intel else "none",
            "intel_verdict_light": job.company.intel.verdict_light if job.company.intel else None,
        }
        if job.company
        else None,
        "city": job.city,
        "district": job.district,
        "salary_raw": job.salary_raw,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "education": job.education,
        "experience": job.experience,
        "welfare_tags": _safe_list(job.welfare_tags_json),
        "hr_active_status": job.hr_active_status,
        "source_url": job.source_url,
        "published_at": job.published_at,
        "action_status": eff_action_status,
        "action_note": eff_action_note,
        "screen_status": eff_screen_status,
        "filter_reasons": eff_filter_reasons,
        "has_full_jd": bool(job.jd_text and len(job.jd_text.strip()) >= 30),
        "latest_analysis": _serialize_analysis(latest),
        "last_seen_at": job.last_seen_at.isoformat() if job.last_seen_at else None,
    }
    if include_detail:
        item["jd_text"] = job.jd_text
        item["hr_name"] = job.hr_name
        item["hr_title"] = job.hr_title
        item["content_hash"] = job.content_hash
        item["analyses"] = [
            {
                **_serialize_analysis(a),  # type: ignore[arg-type]
                "strengths": _safe_list(a.strengths_json),
                "weaknesses": _safe_list(a.weaknesses_json),
                "risks": _safe_list(a.risks_json),
                "interview_questions": _safe_list(a.interview_questions_json),
            }
            for a in sorted(scoped_analyses, key=lambda x: x.created_at, reverse=True)
        ]
    return item


@router.get("/jobs")
def list_jobs(
    q: str = Query(default="", max_length=120),
    city: str = Query(default="", max_length=64),
    salary_min: int | None = Query(default=None, ge=0),
    salary_max: int | None = Query(default=None, ge=0),
    action_status: str = Query(default="all", max_length=32),
    screen_status: Literal["qualified", "filtered", "all"] = Query(default="qualified"),
    analyzed_only: bool = Query(default=False),
    persona_id: int | None = Query(default=None),
    sort: Literal["latest", "score", "salary"] = Query(default="latest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    active_persona = get_active_persona(db, persona_id)
    active_pid = active_persona.id if active_persona is not None else None

    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
    )

    if q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.outerjoin(Company, Job.company_id == Company.id).where(
            or_(Job.title.ilike(kw), Job.jd_text.ilike(kw), Company.name.ilike(kw))
        )
    if city.strip():
        stmt = stmt.where(Job.city.ilike(f"%{city.strip()}%"))
    if salary_min is not None:
        stmt = stmt.where(or_(Job.salary_max >= salary_min, Job.salary_min >= salary_min))
    if salary_max is not None:
        stmt = stmt.where(or_(Job.salary_min <= salary_max, Job.salary_max <= salary_max))

    jobs = db.execute(stmt.order_by(desc(Job.last_seen_at))).unique().scalars().all()
    state_map: dict[int, JobPersonaState] = (
        ensure_persona_states(db, active_persona, jobs=jobs)
        if active_persona is not None
        else {}
    )

    qualified_count = 0
    filtered_count = 0
    filtered: list[Job] = []
    for j in jobs:
        pst = state_map.get(j.id)
        st = (pst.screen_status if pst is not None else j.screen_status) or "qualified"
        is_q = st in ("qualified", "manual_rescued")
        if is_q:
            qualified_count += 1
        else:
            filtered_count += 1

        if screen_status == "qualified" and not is_q:
            continue
        if screen_status == "filtered" and is_q:
            continue

        cur_status = (
            pst.action_status
            if pst is not None
            else (j.action.status if j.action else "none")
        )
        if action_status != "all" and cur_status != action_status:
            continue

        scoped_a = (
            [a for a in j.analyses if a.persona_id == active_pid]
            if active_pid is not None
            else list(j.analyses)
        )
        if analyzed_only and not scoped_a:
            continue
        filtered.append(j)

    def _job_best_score(j: Job) -> float:
        sa = (
            [a for a in j.analyses if a.persona_id == active_pid]
            if active_pid is not None
            else list(j.analyses)
        )
        return max((a.total_score for a in sa), default=-1.0)

    if sort == "score":
        filtered.sort(key=_job_best_score, reverse=True)
    elif sort == "salary":
        filtered.sort(key=lambda j: (j.salary_max or j.salary_min or 0), reverse=True)

    total = len(filtered)
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]

    return ok_response(
        [
            _serialize_job(
                j,
                persona_state=state_map.get(j.id),
                active_persona_id=active_pid,
            )
            for j in page_items
        ],
        meta={
            "total": total,
            "page": page,
            "page_size": page_size,
            "qualified_count": qualified_count,
            "filtered_count": filtered_count,
        },
    )


def _merge_company_biz_info(
    company: Company | None, parsed: dict[str, Any]
) -> list[str]:
    """将洗出的干净工商信息与办公地址写入 company.extra_json 与 intel.official_facts。"""
    if company is None:
        return []
    added: list[str] = []
    biz_keys = (
        "company_full_name",
        "legal_representative",
        "established_date",
        "company_type",
        "operating_status",
        "registered_capital",
        "work_address",
        "page_updated_at",
    )
    extra = _safe_obj(company.extra_json, {})
    if not isinstance(extra, dict):
        extra = {}
    changed_extra = False
    for k in biz_keys:
        val = str(parsed.get(k) or "").strip()
        if val and extra.get(k) != val:
            extra[k] = val
            changed_extra = True
            added.append(k)
    if changed_extra:
        company.extra_json = json.dumps(extra, ensure_ascii=False)

    # 同步追加到 CompanyIntel.official_facts_json（去重）
    intel: CompanyIntel | None = company.intel
    if intel is not None:
        facts = _safe_list(intel.official_facts_json)
        new_facts: list[str] = []
        full_name = str(parsed.get("company_full_name") or "").strip()
        if full_name:
            parts: list[str] = []
            if parsed.get("legal_representative"):
                parts.append(f"法人 {parsed['legal_representative']}")
            if parsed.get("established_date"):
                parts.append(f"{parsed['established_date']} 成立")
            if parsed.get("registered_capital"):
                parts.append(f"注册资金 {parsed['registered_capital']}")
            if parsed.get("operating_status"):
                parts.append(str(parsed["operating_status"]))
            summary = f"工商登记：{full_name}" + (f"（{' · '.join(parts)}）" if parts else "")
            new_facts.append(summary)
        addr = str(parsed.get("work_address") or "").strip()
        if addr:
            new_facts.append(f"办公地址：{addr}")
        changed_facts = False
        for nf in new_facts:
            if nf not in facts:
                facts.append(nf)
                changed_facts = True
        if changed_facts:
            intel.official_facts_json = json.dumps(facts, ensure_ascii=False)
    return added


@router.post("/jobs/rescreen")
def trigger_rescreen(db: Session = Depends(get_db)) -> dict[str, Any]:
    return ok_response(rescreen_all_jobs(db))


@router.post("/jobs/parse-preview")
def preview_boss_paste(payload: BossPastePageRequest) -> dict[str, Any]:
    """纯内存实时洗噪预解析，不写入数据库。"""
    parsed = parse_boss_page_text(payload.raw_text, source_url=payload.source_url)
    return ok_response({"parsed": parsed})


@router.post("/jobs/import-paste")
def import_pasted_job(
    payload: BossPastePageRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """零风控：从 BOSS 直聘网页 Ctrl+A→Ctrl+C 整页文本解析并收录新岗位。"""
    parsed = parse_boss_page_text(payload.raw_text, source_url=payload.source_url)
    title = (parsed.get("title") or "").strip()
    if not title:
        raise AppError(
            400,
            "PARSE_TITLE_MISSING",
            "未能从粘贴内容中识别出职位名称，请确认复制了 BOSS 职位详情页顶部标题与薪资区域",
        )

    item: dict[str, Any] = {
        "job_name": title,
        "salary_desc": parsed.get("salary_raw") or "",
        "city_name": parsed.get("city") or "",
        "area_district": parsed.get("district") or "",
        "job_experience": parsed.get("experience") or "",
        "job_degree": parsed.get("education") or "",
        "welfare_list": parsed.get("welfare_tags") or [],
        "boss_name": parsed.get("hr_name") or "",
        "boss_title": parsed.get("hr_title") or "",
        "active_status": parsed.get("hr_active_status") or "",
        "job_desc": parsed.get("jd_text") or "",
        "brand_name": parsed.get("company_name") or "",
        "brand_scale_name": parsed.get("company_scale") or "",
        "brand_stage_name": parsed.get("company_stage") or "",
        "brand_industry": parsed.get("company_industry") or "",
        "url": parsed.get("source_url") or "",
        "encrypt_job_id": parsed.get("encrypt_job_id") or "",
        "info_source": "manual_paste",
    }
    job, created = upsert_job_from_dict(db, item, platform="zhipin")
    if parsed.get("work_address"):
        prev_raw = _safe_obj(job.raw_json, {})
        if isinstance(prev_raw, dict):
            prev_raw["work_address"] = parsed["work_address"]
            job.raw_json = json.dumps(prev_raw, ensure_ascii=False)
    _merge_company_biz_info(job.company, parsed)
    active_persona = get_active_persona(db)
    pst = sync_job_persona_state(db, job, active_persona)
    db.commit()

    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
        .where(Job.id == job.id)
    )
    loaded = db.execute(stmt).unique().scalar_one()
    return ok_response(
        {
            "job": _serialize_job(
                loaded,
                include_detail=True,
                persona_state=pst,
                active_persona_id=active_persona.id if active_persona else None,
            ),
            "created": created,
            "parsed": parsed,
            "warnings": parsed.get("warnings") or [],
        }
    )


@router.post("/jobs/import-list-preview")
def preview_boss_list_paste(payload: BossListPasteRequest) -> dict[str, Any]:
    """零风控：预览 BOSS 搜索列表页整页粘贴的批量拆解结果（不入库）。"""
    parsed = parse_boss_list_page(
        payload.raw_text, default_city=payload.default_city
    )
    return ok_response(parsed)


@router.post("/jobs/import-list")
def import_boss_list_paste(
    payload: BossListPasteRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """零风控：将 BOSS 搜索列表页整页粘贴拆解出的 15–30 个岗位一次性去重入库并触发硬排雷。"""
    parsed = parse_boss_list_page(
        payload.raw_text, default_city=payload.default_city
    )
    items = parsed.get("items") or []
    if not items:
        raise AppError(
            400,
            "LIST_PARSE_EMPTY",
            "未识别出有效岗位卡片，请确认复制了 BOSS 搜索结果列表页（含岗位标题、薪资与公司名）",
        )
    summary = ingest_batch_job_dicts(
        db, items, default_platform=payload.source_platform or "zhipin"
    )
    return ok_response(
        {
            **summary,
            "parsed_count": parsed.get("parsed_count", 0),
            "skipped_blocks": parsed.get("skipped_blocks", 0),
        }
    )


@router.post("/jobs/import-table")
async def import_jobs_table(
    file: UploadFile = File(...),
    default_city: str = Form(default=""),
    default_platform: str = Form(default="manual_table"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """多渠道导入：支持 .xlsx / .csv / .tsv 表格批量入库（自动表头映射 + 去重 + 当前画像硬排雷）。"""
    filename = file.filename or "jobs.csv"
    content = await file.read()
    try:
        parsed = parse_spreadsheet_jobs(
            filename,
            content,
            default_city=default_city,
            default_platform=default_platform,
        )
    except ValueError as exc:
        raise AppError(400, "TABLE_PARSE_ERROR", str(exc)) from exc
    except Exception as exc:
        raise AppError(400, "TABLE_PARSE_ERROR", f"表格解析失败：{exc}") from exc

    items = parsed.get("items") or []
    if not items:
        raise AppError(400, "TABLE_EMPTY", "表格中没有可导入的有效岗位行")

    summary = ingest_batch_job_dicts(
        db, items, default_platform=default_platform or "manual_table"
    )
    return ok_response(
        {
            **summary,
            "filename": filename,
            "mapped_fields": parsed.get("mapped_fields") or {},
            "skipped_rows": parsed.get("skipped_rows", 0),
        }
    )


@router.get("/jobs/import-template.csv")
def download_jobs_import_template() -> Response:
    """下载标准跨平台岗位导入 CSV 模板（UTF-8 BOM，Excel 双击不乱码）。"""
    data = build_csv_template_bytes()
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="job_import_template.csv"'
        },
    )


@router.post("/jobs/{job_id}/screen")
def update_job_screen(
    job_id: int,
    payload: JobScreenUpdate,
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.get(Job, job_id)
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")
    reasons = [] if payload.screen_status == "manual_rescued" else ["用户手动排除"]
    reasons_json = json.dumps(reasons, ensure_ascii=False)

    active_persona = get_active_persona(db, persona_id)
    if active_persona is not None:
        pst = db.execute(
            select(JobPersonaState).where(
                JobPersonaState.job_id == job_id,
                JobPersonaState.persona_id == active_persona.id,
            )
        ).scalar_one_or_none()
        if pst is None:
            pst = JobPersonaState(
                job_id=job_id,
                persona_id=active_persona.id,
                screen_status=payload.screen_status,
                filter_reasons_json=reasons_json,
                action_status="none",
                action_note="",
            )
            db.add(pst)
        else:
            pst.screen_status = payload.screen_status
            pst.filter_reasons_json = reasons_json

    if active_persona is None or active_persona.id == 1:
        job.screen_status = payload.screen_status
        job.filter_reasons_json = reasons_json

    db.commit()
    return ok_response(
        {
            "job_id": job_id,
            "screen_status": payload.screen_status,
            "filter_reasons": reasons,
            "persona_id": active_persona.id if active_persona else 0,
        }
    )


@router.get("/jobs/{job_id}")
def get_job_detail(
    job_id: int,
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
        .where(Job.id == job_id)
    )
    job = db.execute(stmt).unique().scalar_one_or_none()
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")
    active_persona = get_active_persona(db, persona_id)
    pst = (
        ensure_persona_states(db, active_persona, jobs=[job]).get(job.id)
        if active_persona is not None
        else None
    )
    payload = _serialize_job(
        job,
        include_detail=True,
        persona_state=pst,
        active_persona_id=active_persona.id if active_persona else None,
    )
    latest_deliv = db.execute(
        select(DeliveryRecord)
        .where(DeliveryRecord.job_id == job.id)
        .order_by(desc(DeliveryRecord.updated_at))
        .limit(1)
    ).scalar_one_or_none()
    payload["latest_delivery"] = (
        {
            "id": latest_deliv.id,
            "status": latest_deliv.status,
            "sent_at": latest_deliv.sent_at.isoformat() if latest_deliv.sent_at else None,
            "resume_version_id": latest_deliv.resume_version_id,
        }
        if latest_deliv is not None
        else None
    )
    return ok_response(payload)


@router.post("/jobs/{job_id}/action")
def update_job_action(
    job_id: int,
    payload: JobActionUpdate,
    persona_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    job = db.get(Job, job_id)
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")

    active_persona = get_active_persona(db, persona_id)
    clean_note = payload.note.strip()
    updated_at_iso: str | None = None

    if active_persona is not None:
        pst = sync_job_persona_state(db, job, active_persona)
        if pst is not None:
            pst.action_status = payload.status
            pst.action_note = clean_note
            db.flush()
            updated_at_iso = pst.updated_at.isoformat() if pst.updated_at else None

    if active_persona is None or active_persona.id == 1:
        action = db.execute(
            select(JobAction).where(JobAction.job_id == job_id)
        ).scalar_one_or_none()
        if action is None:
            action = JobAction(job_id=job_id, status=payload.status, note=clean_note)
            db.add(action)
        else:
            action.status = payload.status
            action.note = clean_note
        db.flush()
        if updated_at_iso is None:
            updated_at_iso = action.updated_at.isoformat() if action.updated_at else None

    db.commit()
    return ok_response(
        {
            "job_id": job_id,
            "status": payload.status,
            "note": clean_note,
            "persona_id": active_persona.id if active_persona else 0,
            "updated_at": updated_at_iso,
        }
    )


@router.post("/jobs/search")
async def start_boss_search(payload: BossSearchRequest) -> dict[str, Any]:
    from app.config import settings

    if settings.demo_mode:
        raise AppError(
            400,
            "DEMO_MODE_LOCAL_ONLY",
            "当前为云端在线演示模式，已内置脱敏岗位库；真实 BOSS 抓取请在本地 Windows 桌面工作台体验。",
        )
    task = task_manager.start_search_task(payload)
    return ok_response(task)


@router.post("/jobs/{job_id}/detail")
async def refresh_job_detail(
    job_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app.config import settings

    if settings.demo_mode:
        raise AppError(
            400,
            "DEMO_MODE_LOCAL_ONLY",
            "当前为云端在线演示模式，示例岗位已含完整模拟 JD；真实刷新详情仅限本地桌面版运行。",
        )
    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
        .where(Job.id == job_id)
    )
    job = db.execute(stmt).unique().scalar_one_or_none()
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")
    if not job.security_id:
        raise AppError(
            400,
            "MISSING_SECURITY_ID",
            "该岗位缺少 BOSS security_id，无法从平台拉取完整详情",
        )

    remaining = boss_adapter.check_detail_cooldown()
    if remaining > 0:
        raise AppError(
            status_code=429,
            code="DETAIL_COOLDOWN",
            message=f"为防止触发 BOSS 风控，请等待 {remaining} 秒后再尝试自动拉取详情",
            details={"cooldown_remaining": remaining},
        )

    app_settings = db.get(AppSettings, 1)
    prefer_cdp = bool(app_settings.prefer_cdp_browser) if app_settings else True
    cdp_url = (
        app_settings.cdp_url.strip()
        if app_settings and app_settings.cdp_url
        else "http://127.0.0.1:9222"
    )

    res = await boss_adapter.detail(
        job.security_id,
        job_id=job.encrypt_job_id or "",
        lid=job.lid or "",
        prefer_cdp=prefer_cdp,
        cdp_url=cdp_url,
    )
    if not res.ok:
        status_code = 401 if res.error_code == "AUTH_REQUIRED" else 502
        if res.error_code == "CDP_CHROME_NOT_OPEN":
            status_code = 409
        raise AppError(
            status_code=status_code,
            code=res.error_code or "BOSS_DETAIL_FAILED",
            message=res.error_message or "从 BOSS 拉取职位详情失败",
            details={"recovery_action": res.recovery_action},
        )

    merge_detail_into_job(db, job, res.data)
    db.commit()
    db.refresh(job)
    return ok_response(_serialize_job(job, include_detail=True))


@router.post("/jobs/{job_id}/jd")
def save_manual_jd(
    job_id: int, payload: JobJdUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """零风控手动粘贴/更新完整 JD 原文，自动重算 content_hash 与硬排雷状态。"""
    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
        .where(Job.id == job_id)
    )
    job = db.execute(stmt).unique().scalar_one_or_none()
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")

    job.jd_text = payload.jd_text.strip()
    if payload.hr_active_status is not None and payload.hr_active_status.strip():
        job.hr_active_status = payload.hr_active_status.strip()
    welfare = _safe_list(job.welfare_tags_json)
    job.content_hash = compute_content_hash(
        job.title, job.salary_raw, job.jd_text, welfare
    )
    profile = db.get(UserProfile, 1)
    active_persona = get_active_persona(db)
    s_status, s_reasons = evaluate_job_screening(
        job, profile=profile, persona=active_persona
    )
    if active_persona is None or active_persona.id == 1:
        job.screen_status = s_status
        job.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    pst = sync_job_persona_state(db, job, active_persona)
    db.commit()
    db.refresh(job)
    payload = _serialize_job(
        job,
        include_detail=True,
        persona_state=pst,
        active_persona_id=active_persona.id if active_persona else None,
    )
    latest_deliv = db.execute(
        select(DeliveryRecord)
        .where(DeliveryRecord.job_id == job.id)
        .order_by(desc(DeliveryRecord.updated_at))
        .limit(1)
    ).scalar_one_or_none()
    payload["latest_delivery"] = (
        {
            "id": latest_deliv.id,
            "status": latest_deliv.status,
            "sent_at": latest_deliv.sent_at.isoformat() if latest_deliv.sent_at else None,
            "resume_version_id": latest_deliv.resume_version_id,
        }
        if latest_deliv is not None
        else None
    )
    return ok_response(payload)


@router.post("/jobs/{job_id}/paste-page")
def paste_boss_page_into_job(
    job_id: int, payload: BossPastePageRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """零风控：智能解析 BOSS 整页粘贴文本，增量补齐当前岗位缺失字段。"""
    stmt = (
        select(Job)
        .options(
            joinedload(Job.company).joinedload(Company.intel),
            joinedload(Job.action),
            joinedload(Job.analyses),
        )
        .where(Job.id == job_id)
    )
    job = db.execute(stmt).unique().scalar_one_or_none()
    if job is None:
        raise AppError(404, "JOB_NOT_FOUND", f"未找到岗位记录 #{job_id}")

    parsed = parse_boss_page_text(
        payload.raw_text, source_url=payload.source_url or job.source_url
    )
    extracted_fields: list[str] = []

    # 严禁脏兜底：仅在真实提取到干净 jd_text 时才写入
    if parsed.get("jd_text"):
        job.jd_text = parsed["jd_text"].strip()
        extracted_fields.append("jd_text")

    if parsed.get("salary_raw") and not job.salary_raw:
        job.salary_raw = parsed["salary_raw"]
        s_min, s_max = parse_salary_range(parsed["salary_raw"])
        job.salary_min = s_min
        job.salary_max = s_max
        extracted_fields.append("salary_raw")
    if parsed.get("city") and not job.city:
        job.city = parsed["city"]
        extracted_fields.append("city")
    if parsed.get("district") and not job.district:
        job.district = parsed["district"]
        extracted_fields.append("district")
    if parsed.get("experience") and not job.experience:
        job.experience = parsed["experience"]
        extracted_fields.append("experience")
    if parsed.get("education") and not job.education:
        job.education = parsed["education"]
        extracted_fields.append("education")
    if parsed.get("hr_name"):
        job.hr_name = parsed["hr_name"]
        extracted_fields.append("hr_name")
    if parsed.get("hr_title"):
        job.hr_title = parsed["hr_title"]
        extracted_fields.append("hr_title")
    if parsed.get("hr_active_status"):
        job.hr_active_status = parsed["hr_active_status"]
        extracted_fields.append("hr_active_status")
    if payload.source_url.strip():
        job.source_url = payload.source_url.strip()
        extracted_fields.append("source_url")

    existing_welfare = _safe_list(job.welfare_tags_json)
    new_welfare = parsed.get("welfare_tags") or []
    if new_welfare or existing_welfare:
        cleaned_welfare = dedupe_welfare_tags([*existing_welfare, *new_welfare])
        if cleaned_welfare != existing_welfare:
            job.welfare_tags_json = json.dumps(cleaned_welfare, ensure_ascii=False)
            if any(t not in existing_welfare for t in cleaned_welfare):
                extracted_fields.append("welfare_tags")

    if job.company is not None:
        if parsed.get("company_scale") and not job.company.scale:
            job.company.scale = parsed["company_scale"]
            extracted_fields.append("company_scale")
        if parsed.get("company_stage") and not job.company.stage:
            job.company.stage = parsed["company_stage"]
            extracted_fields.append("company_stage")
        if parsed.get("company_industry") and not job.company.industry:
            job.company.industry = parsed["company_industry"]
            extracted_fields.append("company_industry")
        biz_added = _merge_company_biz_info(job.company, parsed)
        for bk in biz_added:
            if bk not in extracted_fields:
                extracted_fields.append(bk)

    if parsed.get("work_address"):
        prev_raw = _safe_obj(job.raw_json, {})
        if isinstance(prev_raw, dict):
            prev_raw["work_address"] = parsed["work_address"]
            job.raw_json = json.dumps(prev_raw, ensure_ascii=False)
        if "work_address" not in extracted_fields:
            extracted_fields.append("work_address")

    merged_welfare_final = _safe_list(job.welfare_tags_json)
    job.content_hash = compute_content_hash(
        job.title, job.salary_raw, job.jd_text, merged_welfare_final
    )
    profile = db.get(UserProfile, 1)
    active_persona = get_active_persona(db)
    pst = sync_job_persona_state(db, job, active_persona)
    if active_persona is None or active_persona.id == 1:
        s_status, s_reasons = evaluate_job_screening(
            job, profile=profile, persona=active_persona
        )
        job.screen_status = s_status
        job.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    db.commit()
    db.refresh(job)
    return ok_response(
        {
            "job": _serialize_job(
                job,
                include_detail=True,
                persona_state=pst,
                active_persona_id=active_persona.id if active_persona else None,
            ),
            "parsed": parsed,
            "extracted_fields": extracted_fields,
            "warnings": parsed.get("warnings") or [],
        }
    )
