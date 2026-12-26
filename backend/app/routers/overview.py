from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    CompanyIntel,
    Job,
    JobAction,
    JobAnalysis,
    JobPersonaState,
    Resume,
    SearchTask,
    UserProfile,
)
from app.schemas import ok_response
from app.services.recalibrate import get_workspace_health_status
from app.services.screening import ensure_persona_states, get_active_persona

router = APIRouter(tags=["overview"])


def _load_list(raw: str) -> list[str]:
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


@router.get("/overview")
def get_overview(
    persona_id: int | None = None, db: Session = Depends(get_db)
) -> dict[str, Any]:
    active_persona = get_active_persona(db, persona_id)
    all_jobs = (
        db.execute(
            select(Job).options(
                joinedload(Job.company).joinedload(Company.intel),
                joinedload(Job.analyses),
                joinedload(Job.action),
            )
        )
        .unique()
        .scalars()
        .all()
    )
    total_jobs = len(all_jobs)
    full_jd_jobs = sum(
        1 for j in all_jobs if j.jd_text and len(j.jd_text.strip()) >= 30
    )

    state_map: dict[int, JobPersonaState] = {}
    if active_persona is not None:
        state_map = ensure_persona_states(db, active_persona, jobs=all_jobs)

    qualified_rows: list[Job] = []
    filtered_jobs = 0
    favorite_jobs = 0
    pending_analysis_jobs = 0
    analyzed_job_ids: set[int] = set()
    high_match_job_ids: set[int] = set()

    for j in all_jobs:
        st = state_map.get(j.id)
        if st is not None:
            sc_status = st.screen_status or "qualified"
            act_status = st.action_status or "none"
        else:
            sc_status = j.screen_status or "qualified"
            act_status = j.action.status if j.action else "none"

        if sc_status in ("qualified", "manual_rescued"):
            qualified_rows.append(j)
        else:
            filtered_jobs += 1

        if act_status == "favorite":
            favorite_jobs += 1
        elif act_status == "pending_analysis":
            pending_analysis_jobs += 1

        scoped_analyses = (
            [a for a in j.analyses if a.persona_id == active_persona.id]
            if active_persona is not None
            else list(j.analyses)
        )
        if scoped_analyses:
            analyzed_job_ids.add(j.id)
            if max(a.total_score for a in scoped_analyses) >= 75.0:
                high_match_job_ids.add(j.id)

    qualified_jobs = len(qualified_rows)
    analyzed_jobs = len(analyzed_job_ids)
    high_match_jobs = len(high_match_job_ids)

    recent_task_rows = (
        db.execute(select(SearchTask).order_by(desc(SearchTask.created_at)).limit(5))
        .scalars()
        .all()
    )
    recent_tasks = [
        {
            "id": t.id,
            "task_type": t.task_type,
            "status": t.status,
            "total_count": t.total_count,
            "processed_count": t.processed_count,
            "error_code": t.error_code,
            "error_message": t.error_message,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in recent_task_rows
    ]

    profile = db.get(UserProfile, 1)
    app_settings = db.get(AppSettings, 1)
    resumes_count = db.execute(select(func.count(Resume.id))).scalar() or 0
    personas_count = db.execute(select(func.count(CapabilityPersona.id))).scalar() or 0
    pending_company_intels = (
        db.execute(
            select(func.count(CompanyIntel.id)).where(CompanyIntel.status == "pending")
        ).scalar()
        or 0
    )

    qualified_intel_completed = 0
    qualified_strong_match = 0
    qualified_green_light = 0
    verdict_counts: dict[str, int] = {"green": 0, "yellow": 0, "red": 0, "none": 0}
    district_counts: dict[str, int] = {}
    quadrant_points: list[dict[str, Any]] = []
    top_candidates: list[dict[str, Any]] = []

    for j in qualified_rows:
        intel = j.company.intel if j.company else None
        intel_done = intel is not None and intel.status == "completed"
        if intel_done:
            qualified_intel_completed += 1
            v_light = (
                intel.verdict_light
                if intel.verdict_light in ("green", "yellow", "red")
                else "yellow"
            )
        else:
            v_light = "none"
        verdict_counts[v_light] = verdict_counts.get(v_light, 0) + 1
        if v_light == "green":
            qualified_green_light += 1

        dist_label = (j.district or "").strip() or "未标区"
        district_counts[dist_label] = district_counts.get(dist_label, 0) + 1

        scoped_a = (
            [a for a in j.analyses if a.persona_id == active_persona.id]
            if active_persona is not None
            else list(j.analyses)
        )
        latest_a = max(scoped_a, key=lambda x: x.created_at) if scoped_a else None
        has_full_jd = bool(j.jd_text and len(j.jd_text.strip()) >= 30)

        if latest_a is not None:
            if latest_a.total_score >= 80.0:
                qualified_strong_match += 1

            if j.salary_min is not None and j.salary_max is not None:
                salary_mid_k: float | None = round(
                    (j.salary_min + j.salary_max) / 2000.0, 1
                )
            elif j.salary_min is not None:
                salary_mid_k = round(j.salary_min / 1000.0, 1)
            elif j.salary_max is not None:
                salary_mid_k = round(j.salary_max / 1000.0, 1)
            else:
                salary_mid_k = None

            point = {
                "job_id": j.id,
                "title": j.title,
                "company_name": j.company.name if j.company else "未知公司",
                "district": dist_label,
                "salary_raw": j.salary_raw,
                "salary_min": j.salary_min,
                "salary_max": j.salary_max,
                "salary_mid_k": salary_mid_k,
                "total_score": round(float(latest_a.total_score), 1),
                "completeness_pct": round(float(latest_a.completeness_pct), 1),
                "recommend_level": latest_a.recommend_level,
                "verdict_light": v_light,
                "has_full_jd": has_full_jd,
                "hr_active_status": j.hr_active_status or "",
            }
            quadrant_points.append(point)
            top_candidates.append(point)

    district_distribution = [
        {"name": name, "count": cnt}
        for name, cnt in sorted(district_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    top_candidates.sort(
        key=lambda p: (1 if p["verdict_light"] == "green" else 0, p["total_score"]),
        reverse=True,
    )
    top_picks = [
        {
            "job_id": p["job_id"],
            "title": p["title"],
            "company_name": p["company_name"],
            "salary_raw": p["salary_raw"],
            "total_score": p["total_score"],
            "verdict_light": p["verdict_light"],
            "has_full_jd": p["has_full_jd"],
        }
        for p in top_candidates[:5]
    ]
    analytics = {
        "funnel": [
            {"stage": "已入库原始岗位", "count": total_jobs},
            {"stage": "通过硬排雷精选池", "count": qualified_jobs},
            {"stage": "已完成公司背调", "count": qualified_intel_completed},
            {"stage": "强烈推荐 (≥80分)", "count": qualified_strong_match},
            {"stage": "绿灯安全公司", "count": qualified_green_light},
        ],
        "quadrant_points": quadrant_points,
        "district_distribution": district_distribution,
        "verdict_distribution": verdict_counts,
        "top_picks": top_picks,
    }

    eff_city = (
        active_persona.target_city
        if active_persona is not None and active_persona.target_city
        else (profile.target_city if profile else "")
    )
    eff_sal_min = (
        int(active_persona.salary_min)
        if active_persona is not None
        else (profile.salary_min if profile else 0)
    )
    eff_sal_max = (
        int(active_persona.salary_max)
        if active_persona is not None
        else (profile.salary_max if profile else 0)
    )

    return ok_response(
        {
            "total_jobs": total_jobs,
            "qualified_jobs": qualified_jobs,
            "filtered_jobs": filtered_jobs,
            "full_jd_jobs": full_jd_jobs,
            "analyzed_jobs": analyzed_jobs,
            "high_match_jobs": high_match_jobs,
            "favorite_jobs": favorite_jobs,
            "pending_analysis_jobs": pending_analysis_jobs,
            "qualified_intel_completed": qualified_intel_completed,
            "qualified_strong_match": qualified_strong_match,
            "qualified_green_light": qualified_green_light,
            "resumes_count": resumes_count,
            "personas_count": personas_count,
            "pending_company_intels": pending_company_intels,
            "analytics": analytics,
            "active_persona": {
                "id": active_persona.id,
                "name": active_persona.name,
                "positioning_summary": active_persona.positioning_summary,
                "recommended_keywords": _load_list(active_persona.recommended_keywords_json),
                "target_city": eff_city,
                "salary_min": eff_sal_min,
                "salary_max": eff_sal_max,
                "experience_tier": active_persona.experience_tier or "entry",
                "graduation_year": active_persona.graduation_year or "",
                "major_category": active_persona.major_category or "general",
            }
            if active_persona
            else None,
            "ai_mode": app_settings.ai_mode if app_settings else "agent",
            "has_api_key": bool(app_settings and app_settings.api_key_stored),
            "profile_summary": {
                "education": profile.education if profile else "",
                "target_city": eff_city,
                "current_role": profile.current_role if profile else "",
                "current_industry": profile.current_industry if profile else "",
                "salary_min": eff_sal_min,
                "salary_max": eff_sal_max,
                "target_directions": _load_list(
                    profile.target_directions_json if profile else "[]"
                ),
                "profile_version": profile.profile_version if profile else 1,
            },
            "recent_tasks": recent_tasks,
            "workspace_health": get_workspace_health_status(
                db, active_persona.id if active_persona else None
            ),
        }
    )
