from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import Company, CompanyIntel, Job
from app.schemas import CompanyIntelUpsert, ok_response
from app.services.ai_engine import build_company_intel_agent_prompt

router = APIRouter(tags=["companies"])


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def serialize_company_intel(company: Company, intel: CompanyIntel | None) -> dict[str, Any]:
    official_fallback = [
        f"{label}：{val}"
        for label, val in [
            ("行业", company.industry),
            ("规模", company.scale),
            ("融资阶段", company.stage),
            ("城市", company.city),
        ]
        if val
    ]
    if intel is None:
        return {
            "company_id": company.id,
            "company_name": company.name,
            "scale": company.scale,
            "industry": company.industry,
            "stage": company.stage,
            "city": company.city,
            "info_source": company.info_source,
            "status": "none",
            "official_facts": official_fallback,
            "public_findings": [],
            "reputation_signals": [],
            "risk_alerts": [],
            "unknown_items": ["企业实际加班/双休情况", "业务稳定性与晋升通道", "公开工商与风险记录"],
            "hr_verify_questions": [],
            "business_model": "",
            "work_environment": "",
            "verdict_light": "yellow",
            "icebreaker_scripts": [],
            "overall_assessment": "",
            "source_engine": "",
            "updated_at": None,
        }
    return {
        "company_id": company.id,
        "company_name": company.name,
        "scale": company.scale,
        "industry": company.industry,
        "stage": company.stage,
        "city": company.city,
        "info_source": company.info_source,
        "status": intel.status,
        "official_facts": _safe_json(intel.official_facts_json, official_fallback),
        "public_findings": _safe_json(intel.public_findings_json, []),
        "reputation_signals": _safe_json(intel.reputation_signals_json, []),
        "risk_alerts": _safe_json(intel.risk_alerts_json, []),
        "unknown_items": _safe_json(intel.unknown_items_json, []),
        "hr_verify_questions": _safe_json(intel.hr_verify_questions_json, []),
        "business_model": intel.business_model or "",
        "work_environment": intel.work_environment or "",
        "verdict_light": intel.verdict_light or "yellow",
        "icebreaker_scripts": _safe_json(intel.icebreaker_scripts_json, []),
        "overall_assessment": intel.overall_assessment,
        "source_engine": intel.source_engine,
        "updated_at": intel.updated_at.isoformat() if intel.updated_at else None,
    }


def upsert_company_intel(db: Session, payload: CompanyIntelUpsert) -> tuple[Company, CompanyIntel]:
    company = db.get(Company, payload.company_id)
    if company is None:
        raise AppError(404, "COMPANY_NOT_FOUND", f"未找到公司记录 #{payload.company_id}")

    intel = db.execute(
        select(CompanyIntel).where(CompanyIntel.company_id == company.id)
    ).scalar_one_or_none()
    if intel is None:
        intel = CompanyIntel(company_id=company.id)
        db.add(intel)

    intel.status = "completed"
    intel.official_facts_json = json.dumps(
        [x.strip() for x in payload.official_facts if x.strip()], ensure_ascii=False
    )
    intel.public_findings_json = json.dumps(
        [x.model_dump() for x in payload.public_findings], ensure_ascii=False
    )
    intel.reputation_signals_json = json.dumps(
        [x.model_dump() for x in payload.reputation_signals], ensure_ascii=False
    )
    intel.risk_alerts_json = json.dumps(
        [x.strip() for x in payload.risk_alerts if x.strip()], ensure_ascii=False
    )
    intel.unknown_items_json = json.dumps(
        [x.strip() for x in payload.unknown_items if x.strip()], ensure_ascii=False
    )
    intel.hr_verify_questions_json = json.dumps(
        [x.strip() for x in payload.hr_verify_questions if x.strip()], ensure_ascii=False
    )
    intel.business_model = payload.business_model.strip()
    intel.work_environment = payload.work_environment.strip()
    intel.verdict_light = payload.verdict_light
    intel.icebreaker_scripts_json = json.dumps(
        [x.strip() for x in payload.icebreaker_scripts if x.strip()], ensure_ascii=False
    )
    intel.overall_assessment = payload.overall_assessment.strip()
    intel.source_engine = payload.source_engine
    db.commit()
    db.refresh(intel)
    return company, intel


@router.get("/companies/{company_id}/intel")
def get_company_intel(company_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    company = db.get(Company, company_id)
    if company is None:
        raise AppError(404, "COMPANY_NOT_FOUND", f"未找到公司记录 #{company_id}")
    intel = db.execute(
        select(CompanyIntel).where(CompanyIntel.company_id == company_id)
    ).scalar_one_or_none()
    return ok_response(serialize_company_intel(company, intel))


@router.post("/companies/{company_id}/intel/request")
def request_company_intel(company_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    company = db.get(Company, company_id)
    if company is None:
        raise AppError(404, "COMPANY_NOT_FOUND", f"未找到公司记录 #{company_id}")
    intel = db.execute(
        select(CompanyIntel).where(CompanyIntel.company_id == company_id)
    ).scalar_one_or_none()
    if intel is None:
        intel = CompanyIntel(company_id=company_id, status="pending")
        db.add(intel)
    else:
        intel.status = "pending"
    db.commit()
    db.refresh(intel)

    jobs = (
        db.execute(select(Job).where(Job.company_id == company_id).limit(5)).scalars().all()
    )
    prompt = build_company_intel_agent_prompt(company, jobs)
    return ok_response(
        {
            **serialize_company_intel(company, intel),
            "agent_prompt": prompt,
        }
    )


@router.put("/companies/{company_id}/intel")
def save_company_intel(
    company_id: int, payload: CompanyIntelUpsert, db: Session = Depends(get_db)
) -> dict[str, Any]:
    payload.company_id = company_id
    company, intel = upsert_company_intel(db, payload)
    return ok_response(serialize_company_intel(company, intel))
