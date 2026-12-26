from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.models import AppSettings, CapabilityPersona, Resume, UserProfile
from app.schemas import (
    PersonaSettingsUpdate,
    PersonaUpsert,
    ResumeCreate,
    ResumeUpdate,
    ok_response,
)
from app.services.ai_engine import build_persona_agent_prompt, extract_persona_via_api
from app.services.docx_inplace import extract_docx_slots
from app.services.resume_parser import hash_text, parse_resume_bytes
from app.services.screening import ensure_persona_states, rescreen_jobs_for_persona

router = APIRouter(tags=["resumes"])


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _save_original_resume_file(resume_id: int, filename: str, content: bytes) -> tuple[str, str]:
    settings.ensure_dirs()
    ext = Path(filename or "resume.txt").suffix.lower().lstrip(".") or "txt"
    stem = Path(filename or "resume").stem
    safe_stem = re.sub(r'[\\/:*?"<>|\r\n\s]+', "_", stem).strip("_")[:40] or "master"
    target = settings.resume_files_dir / f"resume_{resume_id}_{safe_stem}.{ext}"
    target.write_bytes(content)
    return target.relative_to(settings.data_path).as_posix(), ext


def serialize_resume(r: Resume, include_text: bool = False) -> dict[str, Any]:
    rel_path = (r.original_file_path or "").strip()
    has_file = False
    if rel_path:
        abs_path = (settings.data_path / rel_path).resolve()
        try:
            abs_path.relative_to(settings.data_path.resolve())
            has_file = abs_path.is_file()
        except ValueError:
            has_file = False

    slots = _safe_json(r.docx_slots_json, [])
    if not isinstance(slots, list):
        slots = []
    editable_count = sum(1 for s in slots if isinstance(s, dict) and not s.get("locked"))
    locked_count = sum(1 for s in slots if isinstance(s, dict) and s.get("locked"))

    data: dict[str, Any] = {
        "id": r.id,
        "name": r.name,
        "file_name": r.file_name,
        "file_type": r.file_type,
        "text_length": len(r.raw_text or ""),
        "preview": (r.raw_text or "")[:180],
        "content_hash": r.content_hash,
        "is_primary": r.is_primary,
        "has_original_file": has_file,
        "original_file_ext": (r.original_file_ext or "").lower(),
        "editable_slots_count": editable_count,
        "locked_slots_count": locked_count,
        "personas_count": len(r.personas) if r.personas is not None else 0,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }
    if include_text:
        data["raw_text"] = r.raw_text
        data["docx_slots"] = slots
    return data


def serialize_persona(p: CapabilityPersona) -> dict[str, Any]:
    return {
        "id": p.id,
        "resume_id": p.resume_id,
        "name": p.name,
        "positioning_summary": p.positioning_summary,
        "core_strengths": _safe_json(p.core_strengths_json, []),
        "target_job_families": _safe_json(p.target_job_families_json, []),
        "avoid_red_flags": _safe_json(p.avoid_red_flags_json, []),
        "recommended_keywords": _safe_json(p.recommended_keywords_json, []),
        "target_city": p.target_city or "深圳",
        "salary_min": int(p.salary_min if p.salary_min is not None else 8000),
        "salary_max": int(p.salary_max if p.salary_max is not None else 12000),
        "experience_tier": p.experience_tier or "entry",
        "graduation_year": p.graduation_year or "",
        "major_category": p.major_category or "general",
        "custom_red_flags": _safe_json(p.custom_red_flags_json, []),
        "persona_version": p.persona_version,
        "source_resume_hash": p.source_resume_hash or "",
        "source_engine": p.source_engine,
        "is_active": p.is_active,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def save_persona_record(db: Session, payload: PersonaUpsert) -> CapabilityPersona:
    linked_resume: Resume | None = None
    if payload.resume_id is not None:
        linked_resume = db.get(Resume, payload.resume_id)
        if linked_resume is None:
            raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{payload.resume_id}")

    has_any = db.execute(select(CapabilityPersona.id).limit(1)).scalar_one_or_none() is not None
    should_activate = payload.activate or not has_any
    if should_activate:
        for existing in db.execute(
            select(CapabilityPersona).where(CapabilityPersona.is_active.is_(True))
        ).scalars():
            existing.is_active = False

    persona = CapabilityPersona(
        resume_id=payload.resume_id,
        name=payload.name.strip(),
        positioning_summary=payload.positioning_summary.strip(),
        core_strengths_json=json.dumps(
            [s.model_dump() for s in payload.core_strengths], ensure_ascii=False
        ),
        target_job_families_json=json.dumps(
            [f.model_dump() for f in payload.target_job_families], ensure_ascii=False
        ),
        avoid_red_flags_json=json.dumps(
            [r.strip() for r in payload.avoid_red_flags if r.strip()], ensure_ascii=False
        ),
        recommended_keywords_json=json.dumps(
            [k.strip() for k in payload.recommended_keywords if k.strip()], ensure_ascii=False
        ),
        target_city=payload.target_city.strip() or "深圳",
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        experience_tier=payload.experience_tier,
        graduation_year=payload.graduation_year.strip(),
        major_category=payload.major_category,
        custom_red_flags_json=json.dumps(
            [c.strip() for c in payload.custom_red_flags if c.strip()], ensure_ascii=False
        ),
        persona_version=1,
        source_resume_hash=linked_resume.content_hash if linked_resume is not None else "",
        source_engine=payload.source_engine,
        is_active=should_activate,
    )
    db.add(persona)
    db.commit()
    db.refresh(persona)
    ensure_persona_states(db, persona)
    return persona


@router.get("/resumes")
def list_resumes(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.execute(select(Resume).order_by(desc(Resume.updated_at))).scalars().all()
    return ok_response([serialize_resume(r) for r in rows])


@router.get("/resumes/{resume_id}")
def get_resume(resume_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = db.get(Resume, resume_id)
    if row is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    return ok_response(serialize_resume(row, include_text=True))


@router.post("/resumes")
def create_resume(payload: ResumeCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    if payload.is_primary:
        for existing in db.execute(
            select(Resume).where(Resume.is_primary.is_(True))
        ).scalars():
            existing.is_primary = False
    row = Resume(
        name=payload.name.strip(),
        file_name="",
        file_type="text",
        raw_text=payload.raw_text.strip(),
        content_hash=hash_text(payload.raw_text),
        is_primary=payload.is_primary,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok_response(serialize_resume(row, include_text=True))


@router.post("/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    name: str = Form(default=""),
    is_primary: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    filename = file.filename or "resume.txt"
    content = await file.read()
    file_type, text = parse_resume_bytes(filename, content)

    display_name = name.strip() or filename.rsplit(".", 1)[0][:120]
    if is_primary:
        for existing in db.execute(
            select(Resume).where(Resume.is_primary.is_(True))
        ).scalars():
            existing.is_primary = False

    row = Resume(
        name=display_name,
        file_name=filename,
        file_type=file_type,
        raw_text=text,
        content_hash=hash_text(text),
        is_primary=is_primary,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    rel_path, ext = _save_original_resume_file(row.id, filename, content)
    row.original_file_path = rel_path
    row.original_file_ext = ext
    if ext == "docx":
        try:
            row.docx_slots_json = json.dumps(extract_docx_slots(content), ensure_ascii=False)
        except Exception:
            row.docx_slots_json = "[]"
    db.commit()
    db.refresh(row)
    return ok_response(serialize_resume(row, include_text=True))


@router.post("/resumes/{resume_id}/attach-file")
async def attach_resume_original_file(
    resume_id: int,
    file: UploadFile = File(...),
    sync_text: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = db.get(Resume, resume_id)
    if row is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    filename = file.filename or "resume.docx"
    content = await file.read()
    file_type, extracted_text = parse_resume_bytes(filename, content)

    rel_path, ext = _save_original_resume_file(row.id, filename, content)
    row.file_name = filename
    row.file_type = file_type
    row.original_file_path = rel_path
    row.original_file_ext = ext
    if ext == "docx":
        try:
            row.docx_slots_json = json.dumps(extract_docx_slots(content), ensure_ascii=False)
        except Exception:
            row.docx_slots_json = "[]"
    else:
        row.docx_slots_json = "[]"
    if sync_text and extracted_text:
        row.raw_text = extracted_text
        row.content_hash = hash_text(extracted_text)
    db.commit()
    db.refresh(row)
    return ok_response(serialize_resume(row, include_text=True))


@router.get("/resumes/{resume_id}/download-original")
def download_original_resume(resume_id: int, db: Session = Depends(get_db)) -> FileResponse:
    row = db.get(Resume, resume_id)
    if row is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    rel = (row.original_file_path or "").strip()
    if not rel:
        raise AppError(404, "ORIGINAL_FILE_NOT_FOUND", "该简历尚未存档原始文件")
    abs_path = (settings.data_path / rel).resolve()
    try:
        abs_path.relative_to(settings.data_path.resolve())
    except ValueError as exc:
        raise AppError(403, "INVALID_FILE_PATH", "非法文件路径") from exc
    if not abs_path.is_file():
        raise AppError(404, "ORIGINAL_FILE_NOT_FOUND", "磁盘上未找到原始简历文件")
    dl_name = row.file_name or abs_path.name
    encoded = quote(dl_name, safe="")
    return FileResponse(
        str(abs_path),
        filename=abs_path.name,
        headers={
            "Content-Disposition": f'attachment; filename="resume_{resume_id}.{row.original_file_ext or "bin"}"; filename*=UTF-8\'\'{encoded}'
        },
    )


@router.put("/resumes/{resume_id}")
def update_resume(
    resume_id: int, payload: ResumeUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    row = db.get(Resume, resume_id)
    if row is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    if payload.is_primary:
        for existing in db.execute(
            select(Resume).where(Resume.is_primary.is_(True), Resume.id != resume_id)
        ).scalars():
            existing.is_primary = False
    row.name = payload.name.strip()
    row.raw_text = payload.raw_text.strip()
    row.content_hash = hash_text(row.raw_text)
    row.is_primary = payload.is_primary
    db.commit()
    db.refresh(row)
    return ok_response(serialize_resume(row, include_text=True))


@router.delete("/resumes/{resume_id}")
def delete_resume(resume_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = db.get(Resume, resume_id)
    if row is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    db.delete(row)
    db.commit()
    return ok_response({"deleted_id": resume_id})


@router.post("/resumes/{resume_id}/extract-persona")
async def extract_persona(
    resume_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise AppError(404, "RESUME_NOT_FOUND", f"未找到简历 #{resume_id}")
    profile = db.get(UserProfile, 1)
    app_settings = db.get(AppSettings, 1)

    if app_settings is None or app_settings.ai_mode == "agent":
        return ok_response(
            {
                "mode": "agent",
                "resume_id": resume_id,
                "agent_prompt": build_persona_agent_prompt(resume, profile),
                "persona": None,
            }
        )

    raw_json = await extract_persona_via_api(app_settings, resume, profile)
    payload = PersonaUpsert(
        resume_id=resume.id,
        name=str(raw_json.get("name") or f"{resume.name} · 优势画像")[:120],
        positioning_summary=str(raw_json.get("positioning_summary") or ""),
        core_strengths=raw_json.get("core_strengths") or [],
        target_job_families=raw_json.get("target_job_families") or [],
        avoid_red_flags=raw_json.get("avoid_red_flags") or [],
        recommended_keywords=raw_json.get("recommended_keywords") or [],
        source_engine=app_settings.ai_mode,  # type: ignore[arg-type]
        activate=True,
    )
    persona = save_persona_record(db, payload)
    return ok_response(
        {
            "mode": app_settings.ai_mode,
            "resume_id": resume_id,
            "agent_prompt": None,
            "persona": serialize_persona(persona),
        }
    )


@router.get("/personas")
def list_personas(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = (
        db.execute(
            select(CapabilityPersona).order_by(
                desc(CapabilityPersona.is_active), desc(CapabilityPersona.updated_at)
            )
        )
        .scalars()
        .all()
    )
    return ok_response([serialize_persona(p) for p in rows])


@router.post("/personas")
def create_persona(payload: PersonaUpsert, db: Session = Depends(get_db)) -> dict[str, Any]:
    persona = save_persona_record(db, payload)
    return ok_response(serialize_persona(persona))


@router.put("/personas/{persona_id}")
def update_persona_settings(
    persona_id: int, payload: PersonaSettingsUpdate, db: Session = Depends(get_db)
) -> dict[str, Any]:
    target = db.get(CapabilityPersona, persona_id)
    if target is None:
        raise AppError(404, "PERSONA_NOT_FOUND", f"未找到优势画像 #{persona_id}")
    target.name = payload.name.strip()
    target.target_city = payload.target_city.strip()
    target.salary_min = payload.salary_min
    target.salary_max = payload.salary_max
    target.experience_tier = payload.experience_tier
    target.graduation_year = payload.graduation_year.strip()
    target.major_category = payload.major_category
    target.custom_red_flags_json = json.dumps(
        [c.strip() for c in payload.custom_red_flags if c.strip()], ensure_ascii=False
    )
    target.persona_version = (target.persona_version or 1) + 1
    db.commit()
    db.refresh(target)
    rescreen_counts = rescreen_jobs_for_persona(db, target)
    return ok_response(
        {
            "persona": serialize_persona(target),
            "rescreen_counts": rescreen_counts,
        }
    )


@router.post("/personas/{persona_id}/activate")
def activate_persona(persona_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    target = db.get(CapabilityPersona, persona_id)
    if target is None:
        raise AppError(404, "PERSONA_NOT_FOUND", f"未找到优势画像 #{persona_id}")
    for p in db.execute(select(CapabilityPersona)).scalars():
        p.is_active = p.id == persona_id
    db.commit()
    db.refresh(target)
    ensure_persona_states(db, target)
    return ok_response(serialize_persona(target))


@router.delete("/personas/{persona_id}")
def delete_persona(persona_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    target = db.get(CapabilityPersona, persona_id)
    if target is None:
        raise AppError(404, "PERSONA_NOT_FOUND", f"未找到优势画像 #{persona_id}")
    db.delete(target)
    db.commit()
    return ok_response({"deleted_id": persona_id})
