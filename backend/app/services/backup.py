from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.errors import AppError
from app.models import Job, JobAnalysis

SAFE_BACKUP_NAME = re.compile(r"^[A-Za-z0-9._-]+\.db$")


def _backup_sqlite(src: Path, dst: Path) -> None:
    if not src.exists():
        raise AppError(404, "DB_NOT_FOUND", f"数据库文件不存在：{src.name}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(src), timeout=10.0)
    dst_conn = sqlite3.connect(str(dst), timeout=10.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()


def create_backup(prefix: str = "job_assistant") -> dict[str, Any]:
    settings.ensure_dirs()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")[:19]
    filename = f"{prefix}_{ts}.db"
    target = settings.backup_dir / filename
    _backup_sqlite(settings.db_path, target)
    stat = target.stat()
    return {
        "filename": filename,
        "size_bytes": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }


def list_backups() -> list[dict[str, Any]]:
    settings.ensure_dirs()
    items: list[dict[str, Any]] = []
    for path in settings.backup_dir.glob("*.db"):
        if not path.is_file():
            continue
        stat = path.stat()
        items.append(
            {
                "filename": path.name,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).isoformat(),
            }
        )
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return items


def restore_backup(filename: str) -> dict[str, Any]:
    if not SAFE_BACKUP_NAME.match(filename) or "/" in filename or "\\" in filename:
        raise AppError(400, "INVALID_BACKUP_NAME", "备份文件名不合法")
    source = (settings.backup_dir / filename).resolve()
    if source.parent != settings.backup_dir.resolve() or not source.exists():
        raise AppError(404, "BACKUP_NOT_FOUND", f"未找到备份文件：{filename}")

    safety = create_backup(prefix="pre_restore")
    _backup_sqlite(source, settings.db_path)

    return {
        "restored_from": filename,
        "safety_backup": safety["filename"],
    }


def _safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def build_export_rows(db: Session) -> list[dict[str, Any]]:
    stmt = (
        select(Job)
        .options(joinedload(Job.company), joinedload(Job.action), joinedload(Job.analyses))
        .order_by(desc(Job.last_seen_at))
    )
    jobs = db.execute(stmt).unique().scalars().all()
    rows: list[dict[str, Any]] = []
    for job in jobs:
        latest: JobAnalysis | None = (
            max(job.analyses, key=lambda a: a.created_at) if job.analyses else None
        )
        rows.append(
            {
                "id": job.id,
                "platform": job.platform,
                "title": job.title,
                "company": job.company.name if job.company else "",
                "company_scale": job.company.scale if job.company else "",
                "company_industry": job.company.industry if job.company else "",
                "city": job.city,
                "district": job.district,
                "salary_raw": job.salary_raw,
                "salary_min": job.salary_min,
                "salary_max": job.salary_max,
                "education": job.education,
                "experience": job.experience,
                "welfare_tags": _safe_json_loads(job.welfare_tags_json, []),
                "hr_active_status": job.hr_active_status,
                "action_status": job.action.status if job.action else "none",
                "note": job.action.note if job.action else "",
                "total_score": latest.total_score if latest else None,
                "completeness_pct": latest.completeness_pct if latest else None,
                "recommend_level": latest.recommend_level if latest else "",
                "source_url": job.source_url,
                "published_at": job.published_at or "",
                "first_seen_at": job.first_seen_at.isoformat() if job.first_seen_at else "",
            }
        )
    return rows


def export_csv_bytes(rows: list[dict[str, Any]]) -> bytes:
    fieldnames = [
        "id",
        "platform",
        "title",
        "company",
        "company_scale",
        "company_industry",
        "city",
        "district",
        "salary_raw",
        "salary_min",
        "salary_max",
        "education",
        "experience",
        "welfare_tags",
        "hr_active_status",
        "action_status",
        "note",
        "total_score",
        "completeness_pct",
        "recommend_level",
        "source_url",
        "published_at",
        "first_seen_at",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        item = dict(row)
        item["welfare_tags"] = " / ".join(item["welfare_tags"])
        writer.writerow(item)
    return buf.getvalue().encode("utf-8-sig")
