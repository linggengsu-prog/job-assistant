from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, Job, UserProfile
from app.services.screening import (
    evaluate_job_screening,
    get_active_persona,
    sync_job_persona_state,
)

_K_RANGE_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*[-~至]\s*(\d+(?:\.\d+)?)\s*[Kk千]"
)
_YUAN_MONTH_RE = re.compile(
    r"^\s*(\d+)\s*[-~至]\s*(\d+)\s*元\s*/?\s*月"
)


def parse_salary_range(salary_raw: str) -> tuple[int | None, int | None]:
    """解析常见月薪区间文本，无法可靠识别时返回 (None, None) 而非猜测。"""
    if not salary_raw:
        return None, None
    text = salary_raw.strip()
    if any(skip in text for skip in ("面议", "元/天", "/天", "元/时", "/时", "元/周")):
        return None, None

    m_k = _K_RANGE_RE.match(text)
    if m_k:
        lo = int(round(float(m_k.group(1)) * 1000))
        hi = int(round(float(m_k.group(2)) * 1000))
        return (lo, hi) if lo <= hi else (hi, lo)

    m_y = _YUAN_MONTH_RE.match(text)
    if m_y:
        lo = int(m_y.group(1))
        hi = int(m_y.group(2))
        return (lo, hi) if lo <= hi else (hi, lo)

    return None, None


def compute_content_hash(
    title: str,
    salary_raw: str,
    jd_text: str,
    welfare_tags: list[str],
) -> str:
    payload = json.dumps(
        {
            "title": (title or "").strip(),
            "salary_raw": (salary_raw or "").strip(),
            "jd_text": (jd_text or "").strip(),
            "welfare_tags": sorted(str(t).strip() for t in welfare_tags if str(t).strip()),
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_job_items(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("jobs", "items", "list", "results", "jobList"):
            val = data.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
    return []


def _first_str(item: dict[str, Any], keys: tuple[str, ...]) -> str:
    for k in keys:
        v = item.get(k)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return ""


def _extract_welfare(item: dict[str, Any]) -> list[str]:
    for key in ("welfare_list", "welfare", "welfare_tags", "benefits", "skills"):
        val = item.get(key)
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and val.strip():
            return [s.strip() for s in re.split(r"[,，、/]", val) if s.strip()]
    return []


def _safe_json_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _upsert_company(
    db: Session,
    *,
    name: str,
    scale: str = "",
    industry: str = "",
    stage: str = "",
    city: str = "",
) -> Company | None:
    clean_name = name.strip()
    if not clean_name:
        return None
    company = db.execute(
        select(Company).where(Company.name == clean_name)
    ).scalar_one_or_none()
    if company is None:
        company = Company(
            name=clean_name,
            scale=scale.strip(),
            industry=industry.strip(),
            stage=stage.strip(),
            city=city.strip(),
            info_source="official_boss",
        )
        db.add(company)
        db.flush()
    else:
        if scale.strip() and not company.scale:
            company.scale = scale.strip()
        if industry.strip() and not company.industry:
            company.industry = industry.strip()
        if stage.strip() and not company.stage:
            company.stage = stage.strip()
        if city.strip() and not company.city:
            company.city = city.strip()
        company.updated_at = datetime.now(timezone.utc)
    return company


def _find_existing_job(
    db: Session,
    platform: str,
    encrypt_job_id: str,
    security_id: str,
    title: str,
    company_id: int | None,
    city: str,
) -> Job | None:
    if encrypt_job_id:
        existing = db.execute(
            select(Job).where(
                Job.platform == platform, Job.encrypt_job_id == encrypt_job_id
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
    if security_id:
        existing = db.execute(
            select(Job).where(Job.platform == platform, Job.security_id == security_id)
        ).scalar_one_or_none()
        if existing is not None:
            return existing
    if not encrypt_job_id and not security_id and company_id is not None:
        return db.execute(
            select(Job).where(
                Job.platform == platform,
                Job.title == title,
                Job.company_id == company_id,
                Job.city == city,
            )
        ).scalar_one_or_none()
    return None


def upsert_job_from_dict(
    db: Session, item: dict[str, Any], platform: str = "zhipin"
) -> tuple[Job, bool]:
    title = _first_str(item, ("job_name", "title", "position_name", "name"))
    if not title:
        raise ValueError("岗位记录缺少标题字段")

    company_raw = item.get("company")
    company_obj = company_raw if isinstance(company_raw, dict) else {}
    company_name = (
        _first_str(item, ("brand_name", "company_name", "company"))
        if not isinstance(company_raw, dict)
        else _first_str(company_obj, ("name", "brand_name", "company_name"))
    )
    company_scale = _first_str(
        item, ("brand_scale_name", "company_scale", "scale")
    ) or _first_str(company_obj, ("scale", "brand_scale_name"))
    company_industry = _first_str(
        item, ("brand_industry", "company_industry", "industry")
    ) or _first_str(company_obj, ("industry", "brand_industry"))
    company_stage = _first_str(
        item, ("brand_stage_name", "company_stage", "stage")
    ) or _first_str(company_obj, ("stage", "brand_stage_name"))

    city = _first_str(item, ("city_name", "city", "location"))
    district = _first_str(item, ("area_district", "district", "business_district"))
    salary_raw = _first_str(item, ("salary_desc", "salary", "salary_raw"))
    salary_min, salary_max = parse_salary_range(salary_raw)

    experience = _first_str(item, ("job_experience", "experience", "exp"))
    education = _first_str(item, ("job_degree", "education", "degree"))
    welfare_tags = _extract_welfare(item)

    encrypt_job_id = _first_str(item, ("encrypt_job_id", "job_id", "encryptJobId"))
    security_id = _first_str(item, ("security_id", "securityId"))
    lid = _first_str(item, ("lid",))

    hr_name = _first_str(item, ("boss_name", "hr_name", "recruiter_name"))
    hr_title = _first_str(item, ("boss_title", "hr_title", "recruiter_title"))
    hr_active_status = _first_str(
        item, ("active_status", "hr_active", "boss_active", "hr_active_status", "active_time_desc")
    )
    jd_text = _first_str(item, ("job_desc", "jd_text", "description", "jd", "post_description"))
    source_url = _first_str(item, ("url", "job_url", "source_url", "link"))
    if not source_url and encrypt_job_id and platform == "zhipin":
        source_url = f"https://www.zhipin.com/job_detail/{encrypt_job_id}.html"
    published_at = _first_str(item, ("publish_time", "published_at", "update_time")) or None

    company = _upsert_company(
        db,
        name=company_name,
        scale=company_scale,
        industry=company_industry,
        stage=company_stage,
        city=city,
    )

    existing = _find_existing_job(
        db,
        platform=platform,
        encrypt_job_id=encrypt_job_id,
        security_id=security_id,
        title=title,
        company_id=company.id if company else None,
        city=city,
    )

    now = datetime.now(timezone.utc)
    if existing is None:
        content_hash = compute_content_hash(title, salary_raw, jd_text, welfare_tags)
        job = Job(
            platform=platform,
            encrypt_job_id=encrypt_job_id or None,
            security_id=security_id or None,
            lid=lid or None,
            title=title,
            company_id=company.id if company else None,
            city=city,
            district=district,
            salary_raw=salary_raw,
            salary_min=salary_min,
            salary_max=salary_max,
            education=education,
            experience=experience,
            welfare_tags_json=json.dumps(welfare_tags, ensure_ascii=False),
            jd_text=jd_text,
            hr_name=hr_name,
            hr_title=hr_title,
            hr_active_status=hr_active_status,
            source_url=source_url,
            published_at=published_at,
            content_hash=content_hash,
            raw_json=json.dumps(item, ensure_ascii=False),
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(job)
        db.flush()
        profile = db.get(UserProfile, 1)
        active_persona = get_active_persona(db)
        s_status, s_reasons = evaluate_job_screening(
            job, profile=profile, persona=active_persona
        )
        job.screen_status = s_status
        job.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
        sync_job_persona_state(db, job, active_persona)
        db.flush()
        return job, True

    # 更新已有记录：仅用非空字段覆盖，绝不清空已有 JD
    if encrypt_job_id and not existing.encrypt_job_id:
        existing.encrypt_job_id = encrypt_job_id
    if security_id:
        existing.security_id = security_id
    if lid:
        existing.lid = lid
    if company is not None and existing.company_id is None:
        existing.company_id = company.id
    if city:
        existing.city = city
    if district:
        existing.district = district
    if salary_raw:
        existing.salary_raw = salary_raw
        existing.salary_min = salary_min
        existing.salary_max = salary_max
    if education:
        existing.education = education
    if experience:
        existing.experience = experience
    if welfare_tags:
        existing.welfare_tags_json = json.dumps(welfare_tags, ensure_ascii=False)
    if jd_text:
        existing.jd_text = jd_text
    if hr_name:
        existing.hr_name = hr_name
    if hr_title:
        existing.hr_title = hr_title
    if hr_active_status:
        existing.hr_active_status = hr_active_status
    if source_url:
        existing.source_url = source_url
    if published_at:
        existing.published_at = published_at

    merged_welfare = json.loads(existing.welfare_tags_json or "[]")
    existing.content_hash = compute_content_hash(
        existing.title, existing.salary_raw, existing.jd_text, merged_welfare
    )
    prev_raw = _safe_json_dict(existing.raw_json)
    prev_raw.update(item)
    existing.raw_json = json.dumps(prev_raw, ensure_ascii=False)
    existing.last_seen_at = now
    db.flush()
    profile = db.get(UserProfile, 1)
    active_persona = get_active_persona(db)
    s_status, s_reasons = evaluate_job_screening(
        existing, profile=profile, persona=active_persona
    )
    existing.screen_status = s_status
    existing.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    sync_job_persona_state(db, existing, active_persona)
    db.flush()
    return existing, False


def merge_detail_into_job(db: Session, job: Job, detail_data: Any) -> Job:
    if not isinstance(detail_data, dict):
        return job

    payload = detail_data
    # 兼容嵌套结构 {"job": {...}, "company": {...}}
    nested_job = detail_data.get("job") or detail_data.get("job_info")
    if isinstance(nested_job, dict):
        payload = {**detail_data, **nested_job}

    jd_text = _first_str(
        payload, ("job_desc", "jd_text", "description", "jd", "post_description", "detail")
    )
    if jd_text:
        job.jd_text = jd_text

    hr_name = _first_str(payload, ("boss_name", "hr_name", "recruiter_name"))
    hr_title = _first_str(payload, ("boss_title", "hr_title", "recruiter_title"))
    hr_active = _first_str(
        payload, ("active_status", "hr_active", "boss_active", "active_time_desc")
    )
    if hr_name:
        job.hr_name = hr_name
    if hr_title:
        job.hr_title = hr_title
    if hr_active:
        job.hr_active_status = hr_active

    district = _first_str(payload, ("area_district", "district", "address"))
    if district and not job.district:
        job.district = district[:64]

    welfare = _extract_welfare(payload)
    if welfare:
        job.welfare_tags_json = json.dumps(welfare, ensure_ascii=False)

    company_dict = detail_data.get("company") or detail_data.get("brand")
    if isinstance(company_dict, dict):
        name = _first_str(company_dict, ("name", "brand_name", "company_name"))
        scale = _first_str(company_dict, ("scale", "brand_scale_name"))
        industry = _first_str(company_dict, ("industry", "brand_industry"))
        stage = _first_str(company_dict, ("stage", "brand_stage_name"))
        if job.company is not None:
            if scale and not job.company.scale:
                job.company.scale = scale
            if industry and not job.company.industry:
                job.company.industry = industry
            if stage and not job.company.stage:
                job.company.stage = stage
        elif name:
            comp = _upsert_company(
                db, name=name, scale=scale, industry=industry, stage=stage, city=job.city
            )
            if comp is not None:
                job.company_id = comp.id

    merged_welfare = json.loads(job.welfare_tags_json or "[]")
    job.content_hash = compute_content_hash(
        job.title, job.salary_raw, job.jd_text, merged_welfare
    )
    prev_raw = _safe_json_dict(job.raw_json)
    prev_raw["detail"] = detail_data
    job.raw_json = json.dumps(prev_raw, ensure_ascii=False)
    job.last_seen_at = datetime.now(timezone.utc)
    db.flush()
    profile = db.get(UserProfile, 1)
    active_persona = get_active_persona(db)
    s_status, s_reasons = evaluate_job_screening(
        job, profile=profile, persona=active_persona
    )
    job.screen_status = s_status
    job.filter_reasons_json = json.dumps(s_reasons, ensure_ascii=False)
    sync_job_persona_state(db, job, active_persona)
    db.flush()
    return job
