from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import UserProfile
from app.schemas import ProfileUpdate, ok_response

router = APIRouter(tags=["profile"])


def _serialize_profile(profile: UserProfile) -> dict[str, Any]:
    return {
        "education": profile.education,
        "target_city": profile.target_city,
        "current_role": profile.current_role,
        "current_industry": profile.current_industry,
        "salary_min": profile.salary_min,
        "salary_max": profile.salary_max,
        "target_directions": json.loads(profile.target_directions_json or "[]"),
        "strengths": json.loads(profile.strengths_json or "[]"),
        "preferences": profile.preferences,
        "profile_version": profile.profile_version,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


@router.get("/profile")
def get_profile(db: Session = Depends(get_db)) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    if profile is None:
        raise AppError(404, "PROFILE_NOT_FOUND", "个人求职档案尚未初始化")
    return ok_response(_serialize_profile(profile))


@router.put("/profile")
def update_profile(
    payload: ProfileUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    profile = db.get(UserProfile, 1)
    if profile is None:
        raise AppError(404, "PROFILE_NOT_FOUND", "个人求职档案尚未初始化")

    profile.education = payload.education.strip()
    profile.target_city = payload.target_city.strip()
    profile.current_role = payload.current_role.strip()
    profile.current_industry = payload.current_industry.strip()
    profile.salary_min = payload.salary_min
    profile.salary_max = payload.salary_max
    profile.target_directions_json = json.dumps(
        [d.strip() for d in payload.target_directions if d.strip()],
        ensure_ascii=False,
    )
    profile.strengths_json = json.dumps(
        [s.strip() for s in payload.strengths if s.strip()],
        ensure_ascii=False,
    )
    profile.preferences = payload.preferences.strip()
    profile.profile_version += 1

    db.commit()
    db.refresh(profile)
    return ok_response(_serialize_profile(profile))
