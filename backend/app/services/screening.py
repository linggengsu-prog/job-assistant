from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import CapabilityPersona, Job, JobPersonaState, UserProfile

TITLE_RED_FLAGS = [
    "施工员",
    "监理",
    "土建",
    "土木",
    "机电安装",
    "造价",
    "水电工",
    "驻厂",
    "合伙人",
    "电销",
    "电话销售",
    "网销",
    "地推",
    "招商",
    "置业顾问",
    "保险代理",
    "理财顾问",
    "渠道销售",
    "业务员",
    "房产经纪",
    "主播",
    "客服专员",
]

ENTRY_EXPERIENCE_VALUES = {"", "经验不限", "1年以内", "在校/应届", "应届生"}
ARCH_JD_KEYWORDS = ("建筑学", "土木工程", "施工图纸", "工程监理", "工装交付")
OUTSOURCE_KEYWORDS = ("人力资源", "人才交流", "劳务派遣", "外包")

_EXP_BLOCK_MAP: dict[str, tuple[set[str], str]] = {
    "entry": ({"3-5年", "5-10年", "10年以上"}, "应届/1年内经验"),
    "junior": ({"5-10年", "10年以上"}, "1–3年经验"),
    "mid": ({"10年以上", "在校/应届", "应届生"}, "3–5年经验"),
    "senior": ({"在校/应届", "应届生", "1年以内"}, "5年以上资深经验"),
}


def _safe_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return [str(x).strip() for x in data if str(x).strip()] if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def get_active_persona(
    db: Session, persona_id: int | None = None
) -> CapabilityPersona | None:
    if persona_id is not None and persona_id > 0:
        found = db.get(CapabilityPersona, persona_id)
        if found is not None:
            return found
    active = db.execute(
        select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()
    if active is not None:
        return active
    return db.execute(
        select(CapabilityPersona).order_by(CapabilityPersona.id.asc()).limit(1)
    ).scalar_one_or_none()


def evaluate_job_screening(
    job: Job,
    profile: UserProfile | None = None,
    persona: CapabilityPersona | None = None,
    prev_status: str | None = None,
) -> tuple[str, list[str]]:
    """完全由画像参数驱动的确定性、可解释硬排雷引擎。

    - 若存在 `persona`，优先使用其城市、薪资区间、经验段、届别、专业大类与自定义红线词；
    - 若未提供 `persona`，自动回退至 `profile`；
    - 若用户已在当前画像下手动救回（manual_rescued），保留决定不自动覆写。
    """
    effective_prev = prev_status if prev_status is not None else (
        job.screen_status if persona is None else None
    )
    if effective_prev == "manual_rescued":
        return "manual_rescued", []

    reasons: list[str] = []
    title = (job.title or "").strip()
    jd_text = (job.jd_text or "").strip()
    welfare = _safe_list(job.welfare_tags_json)
    company_name = job.company.name if job.company else ""
    company_industry = job.company.industry if job.company else ""
    company_scale = job.company.scale if job.company else ""
    experience = (job.experience or "").strip()

    # 提取当前画像/档案参数
    salary_min = (
        int(persona.salary_min)
        if persona is not None
        else int(profile.salary_min if profile else 8000)
    )
    salary_max = (
        int(persona.salary_max)
        if persona is not None
        else int(profile.salary_max if profile else 12000)
    )
    experience_tier = (
        (persona.experience_tier or "entry").strip()
        if persona is not None
        else "entry"
    )
    graduation_year = (
        (persona.graduation_year or "").strip()
        if persona is not None
        else "2026"
    )
    major_category = (
        (persona.major_category or "general").strip()
        if persona is not None
        else (
            "media_biz"
            if any(
                k in ((profile.education if profile else "") or "")
                for k in ("新媒体", "传媒", "营销", "管理", "新闻", "广告", "文")
            )
            else "general"
        )
    )
    custom_flags = (
        _safe_list(persona.custom_red_flags_json) if persona is not None else []
    )

    # 1. 标题硬排雷词（工程施工类词仅对非工程专业排雷）
    eng_title_kws = {"施工员", "监理", "土建", "土木", "机电安装", "造价", "水电工", "驻厂"}
    for kw in [*TITLE_RED_FLAGS, *custom_flags]:
        if major_category == "engineering" and kw in eng_title_kws:
            continue
        if kw in title:
            reasons.append(f"标题命中排雷词：{kw}")
            break

    # 2. JD 强建筑/工程施工专业错位（仅对 media_biz 触发）
    if jd_text and major_category == "media_biz":
        hits = [kw for kw in ARCH_JD_KEYWORDS if kw in jd_text]
        if len(hits) >= 2:
            reasons.append(
                f"JD 要求强工程/建筑施工专业背景（{'/'.join(hits[:2])}），与当前画像专业方向不符"
            )

    # 3. 保险行业疑似代理人包装岗
    if "保险" in company_industry:
        has_mgmt_word = any(w in title for w in ("管理", "储备", "主管", "经理", "总监"))
        has_social_ins = any("五险一金" in w for w in welfare)
        if has_mgmt_word or not has_social_ins:
            reasons.append("保险行业疑似代理人/销售包装岗")

    # 4. 第三方人力外包 / 劳务派遣主体
    if any(k in company_industry or k in company_name for k in OUTSOURCE_KEYWORDS):
        reasons.append("发布主体为人力资源/外包服务（非甲方直签风险）")

    # 5. 经验年限动态匹配
    blocked_exps, tier_label = _EXP_BLOCK_MAP.get(
        experience_tier, _EXP_BLOCK_MAP["entry"]
    )
    if experience in blocked_exps:
        reasons.append(f"经验要求（{experience}）与当前画像定位（{tier_label}）不匹配")

    # 6. 薪资底线与小微异常倒挂
    floor = max(4000, salary_min - 1500)
    if job.salary_max is not None and job.salary_max < floor:
        reasons.append(
            f"标薪上限（{job.salary_raw}）显著低于当前画像底线（{floor}元/月）"
        )

    if company_scale == "0-20人":
        if experience in ENTRY_EXPERIENCE_VALUES and (job.salary_min or 0) >= 20000:
            reasons.append(
                f"0-20人小微企业经验不限却标异常高薪（{job.salary_raw}），疑似提成虚标/招商岗"
            )
        if any(w in ("底薪加提成", "保底工资") for w in welfare):
            reasons.append("0-20人小微企业标注底薪加提成/保底工资，疑似偏销售岗")

    # 7. 校招届别冲突（仅在设置了毕业年份时检查，社招留空不触发）
    if graduation_year and re.fullmatch(r"20\d{2}", graduation_year):
        my_yr = int(graduation_year)
        m_grad = re.search(r"(?:20)?(2[4-9]|3[0-5])届", title)
        if m_grad:
            job_yr = 2000 + int(m_grad.group(1))
            if job_yr != my_yr:
                reasons.append(
                    f"标注 {job_yr}届校招，与当前画像 {my_yr}届存在冲突（可手动移回核实）"
                )

    # 8. 资深/高阶岗越级（仅对 entry / junior 触发）
    if experience_tier in ("entry", "junior"):
        overflow = max(20000, int(salary_max * 1.6))
        if job.salary_min is not None and job.salary_min >= overflow:
            if not any("异常高薪" in r for r in reasons):
                reasons.append(
                    f"疑似资深/高阶岗位（起薪 {job.salary_raw} 显著高于当前目标上限 {salary_max}元/月）"
                )
        for senior_kw in ("专家", "架构", "总监", "首席"):
            if senior_kw in title:
                reasons.append(f"标题含高阶职级词「{senior_kw}」，与当前阶段匹配度较低")
                break

    if reasons:
        return "filtered", reasons
    return "qualified", []


def ensure_persona_states(
    db: Session, persona: CapabilityPersona, jobs: list[Job] | None = None
) -> dict[int, JobPersonaState]:
    """确保指定画像下每个岗位都有独立的排雷与操作状态记录。"""
    if jobs is None:
        jobs = (
            db.execute(select(Job).options(joinedload(Job.company)))
            .unique()
            .scalars()
            .all()
        )
    existing_states = {
        s.job_id: s
        for s in db.execute(
            select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
        )
        .scalars()
        .all()
    }
    profile = db.get(UserProfile, 1)
    created_any = False
    for job in jobs:
        if job.id in existing_states:
            continue
        status, reasons = evaluate_job_screening(
            job, profile=profile, persona=persona, prev_status=None
        )
        state = JobPersonaState(
            job_id=job.id,
            persona_id=persona.id,
            screen_status=status,
            filter_reasons_json=json.dumps(reasons, ensure_ascii=False),
            action_status="none",
            action_note="",
        )
        db.add(state)
        existing_states[job.id] = state
        created_any = True
    if created_any:
        db.commit()
    return existing_states


def sync_job_persona_state(
    db: Session, job: Job, persona: CapabilityPersona | None
) -> JobPersonaState | None:
    """单个岗位入库或 JD 更新后，刷新当前激活画像下的排雷状态。"""
    if persona is None:
        return None
    profile = db.get(UserProfile, 1)
    state = db.execute(
        select(JobPersonaState).where(
            JobPersonaState.job_id == job.id,
            JobPersonaState.persona_id == persona.id,
        )
    ).scalar_one_or_none()
    prev_status = state.screen_status if state is not None else None
    s_status, s_reasons = evaluate_job_screening(
        job, profile=profile, persona=persona, prev_status=prev_status
    )
    if state is None:
        state = JobPersonaState(
            job_id=job.id,
            persona_id=persona.id,
            screen_status=s_status,
            filter_reasons_json=json.dumps(s_reasons, ensure_ascii=False),
            action_status="none",
            action_note="",
        )
        db.add(state)
    else:
        state.screen_status = s_status
        state.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    if persona.id == 1:
        job.screen_status = s_status
        job.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    return state


def rescreen_jobs_for_persona(
    db: Session, persona: CapabilityPersona | None
) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    jobs = (
        db.execute(select(Job).options(joinedload(Job.company)))
        .unique()
        .scalars()
        .all()
    )
    counts: dict[str, Any] = {
        "total": len(jobs),
        "qualified": 0,
        "filtered": 0,
        "manual_rescued": 0,
        "persona_id": persona.id if persona else 0,
    }
    if persona is None:
        for job in jobs:
            status, reasons = evaluate_job_screening(job, profile=profile, persona=None)
            job.screen_status = status
            job.filter_reasons_json = json.dumps(reasons, ensure_ascii=False)
            counts[status] = counts.get(status, 0) + 1
        db.commit()
        return counts

    existing_map = {
        s.job_id: s
        for s in db.execute(
            select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
        )
        .scalars()
        .all()
    }
    for job in jobs:
        prev_state = existing_map.get(job.id)
        prev_status = prev_state.screen_status if prev_state is not None else None
        status, reasons = evaluate_job_screening(
            job, profile=profile, persona=persona, prev_status=prev_status
        )
        if prev_state is None:
            prev_state = JobPersonaState(
                job_id=job.id,
                persona_id=persona.id,
                screen_status=status,
                filter_reasons_json=json.dumps(reasons, ensure_ascii=False),
                action_status="none",
                action_note="",
            )
            db.add(prev_state)
        else:
            prev_state.screen_status = status
            prev_state.filter_reasons_json = json.dumps(reasons, ensure_ascii=False)
        if persona.id == 1:
            job.screen_status = status
            job.filter_reasons_json = json.dumps(reasons, ensure_ascii=False)
        counts[status] = counts.get(status, 0) + 1
    db.commit()
    return counts


def rescreen_all_jobs(db: Session) -> dict[str, Any]:
    active = get_active_persona(db)
    return rescreen_jobs_for_persona(db, active)
