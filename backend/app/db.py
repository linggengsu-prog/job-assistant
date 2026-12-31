from __future__ import annotations

import json
from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

settings.ensure_dirs()

SQLITE_URL = f"sqlite:///{settings.db_path.as_posix()}"

engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False, "timeout": 5.0},
    future=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA busy_timeout = 5000;")
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_journal_mode() -> str:
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA journal_mode;")).scalar()
        return str(result).lower() if result else "unknown"


def _safe_migrate_job_analyses() -> None:
    """安全演进 job_analyses 表（保留 jobs/companies 等真实业务数据）。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='job_analyses'"
            )
        ).scalar()
        if not exists:
            return
        cols = [
            row[1]
            for row in conn.execute(text("PRAGMA table_info(job_analyses)")).fetchall()
        ]
        if "persona_id" not in cols:
            row_count = conn.execute(text("SELECT COUNT(*) FROM job_analyses")).scalar() or 0
            if row_count == 0:
                conn.execute(text("DROP TABLE job_analyses"))
                return
            conn.execute(
                text(
                    "ALTER TABLE job_analyses ADD COLUMN persona_id INTEGER NOT NULL DEFAULT 0"
                )
            )
            conn.execute(
                text(
                    "ALTER TABLE job_analyses ADD COLUMN persona_version INTEGER NOT NULL DEFAULT 0"
                )
            )
            conn.execute(
                text(
                    "ALTER TABLE job_analyses ADD COLUMN persona_name VARCHAR(120) NOT NULL DEFAULT ''"
                )
            )
        if "work_content_json" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE job_analyses ADD COLUMN work_content_json TEXT NOT NULL DEFAULT '{}'"
                )
            )
        if "requirements_matrix_json" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE job_analyses ADD COLUMN requirements_matrix_json TEXT NOT NULL DEFAULT '[]'"
                )
            )


def _safe_migrate_company_intels() -> None:
    """为 company_intels 表安全增量补齐商业模式/办公环境/红黄绿灯/话术字段。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='company_intels'")
        ).scalar()
        if not exists:
            return
        cols = [
            row[1]
            for row in conn.execute(text("PRAGMA table_info(company_intels)")).fetchall()
        ]
        add_cols = [
            ("business_model", "TEXT NOT NULL DEFAULT ''"),
            ("work_environment", "TEXT NOT NULL DEFAULT ''"),
            ("verdict_light", "VARCHAR(16) NOT NULL DEFAULT 'yellow'"),
            ("icebreaker_scripts_json", "TEXT NOT NULL DEFAULT '[]'"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cols:
                conn.execute(
                    text(f"ALTER TABLE company_intels ADD COLUMN {col_name} {col_def}")
                )


def _safe_migrate_jobs() -> None:
    """为 jobs 表安全增量补齐自动排雷字段（保留全部真实岗位）。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'")
        ).scalar()
        if not exists:
            return
        cols = [
            row[1] for row in conn.execute(text("PRAGMA table_info(jobs)")).fetchall()
        ]
        if "screen_status" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE jobs ADD COLUMN screen_status VARCHAR(24) NOT NULL DEFAULT 'qualified'"
                )
            )
        if "filter_reasons_json" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE jobs ADD COLUMN filter_reasons_json TEXT NOT NULL DEFAULT '[]'"
                )
            )


def _safe_migrate_app_settings() -> None:
    """为 app_settings 表安全增量补齐 CDP 浏览器复用与自动扩样器字段。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='app_settings'")
        ).scalar()
        if not exists:
            return
        cols = [
            row[1]
            for row in conn.execute(text("PRAGMA table_info(app_settings)")).fetchall()
        ]
        add_cols = [
            ("prefer_cdp_browser", "BOOLEAN NOT NULL DEFAULT 1"),
            ("cdp_url", "VARCHAR(200) NOT NULL DEFAULT 'http://127.0.0.1:9222'"),
            ("auto_collect_enabled", "BOOLEAN NOT NULL DEFAULT 0"),
            ("auto_collect_interval_min", "INTEGER NOT NULL DEFAULT 60"),
            ("auto_collect_per_run", "INTEGER NOT NULL DEFAULT 5"),
            ("auto_collect_daily_cap", "INTEGER NOT NULL DEFAULT 20"),
            ("auto_collect_keywords_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("auto_collect_start_hour", "INTEGER NOT NULL DEFAULT 9"),
            ("auto_collect_end_hour", "INTEGER NOT NULL DEFAULT 21"),
            ("auto_collect_cursor", "INTEGER NOT NULL DEFAULT 0"),
            ("auto_collect_today_date", "VARCHAR(16) NOT NULL DEFAULT ''"),
            ("auto_collect_today_count", "INTEGER NOT NULL DEFAULT 0"),
            ("auto_collect_last_run_at", "VARCHAR(64) NOT NULL DEFAULT ''"),
            ("auto_collect_last_status", "TEXT NOT NULL DEFAULT ''"),
            ("daily_recommend_enabled", "BOOLEAN NOT NULL DEFAULT 1"),
            ("daily_recommend_last_date", "VARCHAR(16) NOT NULL DEFAULT ''"),
            ("daily_recommend_last_run_at", "VARCHAR(64) NOT NULL DEFAULT ''"),
            ("daily_recommend_last_status", "TEXT NOT NULL DEFAULT ''"),
            ("daily_recommend_job_ids_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("daily_recommend_auto_sync_kb", "BOOLEAN NOT NULL DEFAULT 1"),
            ("daily_recommend_last_kb_sync_at", "VARCHAR(64) NOT NULL DEFAULT ''"),
            ("daily_recommend_last_kb_sync_summary", "TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cols:
                conn.execute(
                    text(f"ALTER TABLE app_settings ADD COLUMN {col_name} {col_def}")
                )


def _safe_migrate_capability_personas() -> None:
    """为 capability_personas 安全增量补齐专属工作空间筛选参数列。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='capability_personas'"
            )
        ).scalar()
        if not exists:
            return
        cols = [
            row[1]
            for row in conn.execute(
                text("PRAGMA table_info(capability_personas)")
            ).fetchall()
        ]
        add_cols = [
            ("target_city", "VARCHAR(64) NOT NULL DEFAULT '深圳'"),
            ("salary_min", "INTEGER NOT NULL DEFAULT 8000"),
            ("salary_max", "INTEGER NOT NULL DEFAULT 12000"),
            ("experience_tier", "VARCHAR(32) NOT NULL DEFAULT 'entry'"),
            ("graduation_year", "VARCHAR(16) NOT NULL DEFAULT ''"),
            ("major_category", "VARCHAR(32) NOT NULL DEFAULT 'general'"),
            ("custom_red_flags_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("source_resume_hash", "VARCHAR(64) NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cols:
                conn.execute(
                    text(
                        f"ALTER TABLE capability_personas ADD COLUMN {col_name} {col_def}"
                    )
                )
        # 兼容首份真实简历画像（persona_id=1），保持既有排雷口径 100% 一致
        conn.execute(
            text(
                "UPDATE capability_personas "
                "SET graduation_year='2026', major_category='media_biz', experience_tier='entry' "
                "WHERE id=1 AND graduation_year=''"
            )
        )
        # 回填历史画像的 source_resume_hash，避免升级后对未变更简历误报漂移
        conn.execute(
            text(
                "UPDATE capability_personas "
                "SET source_resume_hash = COALESCE(("
                "  SELECT r.content_hash FROM resumes r WHERE r.id = capability_personas.resume_id"
                "), '') "
                "WHERE (source_resume_hash IS NULL OR source_resume_hash = '') "
                "AND resume_id IS NOT NULL"
            )
        )


def _backfill_initial_persona_states() -> None:
    """首次升级时把既有全局 jobs 排雷与 job_actions 无损回填到 persona_id=1。"""
    from app import models  # noqa: F401
    from sqlalchemy import func, select

    with SessionLocal() as db:
        has_states = (
            db.execute(select(func.count(models.JobPersonaState.id))).scalar() or 0
        )
        if has_states > 0:
            return
        first_persona = db.get(models.CapabilityPersona, 1)
        if first_persona is None:
            first_persona = db.execute(
                select(models.CapabilityPersona)
                .order_by(models.CapabilityPersona.id.asc())
                .limit(1)
            ).scalar_one_or_none()
        if first_persona is None:
            return

        action_map: dict[int, models.JobAction] = {
            a.job_id: a for a in db.execute(select(models.JobAction)).scalars().all()
        }
        jobs = db.execute(select(models.Job)).scalars().all()
        for job in jobs:
            act = action_map.get(job.id)
            db.add(
                models.JobPersonaState(
                    job_id=job.id,
                    persona_id=first_persona.id,
                    screen_status=job.screen_status or "qualified",
                    filter_reasons_json=job.filter_reasons_json or "[]",
                    action_status=act.status if act else "none",
                    action_note=act.note if act else "",
                )
            )
        db.commit()


def _safe_migrate_resumes() -> None:
    """为 resumes 表安全增量补齐原件存档路径与 .docx 槽位字段。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='resumes'")
        ).scalar()
        if not exists:
            return
        cols = [
            row[1] for row in conn.execute(text("PRAGMA table_info(resumes)")).fetchall()
        ]
        add_cols = [
            ("original_file_path", "VARCHAR(500) NOT NULL DEFAULT ''"),
            ("original_file_ext", "VARCHAR(16) NOT NULL DEFAULT ''"),
            ("docx_slots_json", "TEXT NOT NULL DEFAULT '[]'"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cols:
                conn.execute(
                    text(f"ALTER TABLE resumes ADD COLUMN {col_name} {col_def}")
                )


def _safe_migrate_resume_versions() -> None:
    """为 resume_versions 表安全增量补齐原位补丁与导出文件字段。"""
    with engine.begin() as conn:
        exists = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='resume_versions'"
            )
        ).scalar()
        if not exists:
            return
        cols = [
            row[1]
            for row in conn.execute(text("PRAGMA table_info(resume_versions)")).fetchall()
        ]
        add_cols = [
            ("docx_patches_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("preserve_original_layout", "BOOLEAN NOT NULL DEFAULT 0"),
            ("exported_docx_path", "VARCHAR(500) NOT NULL DEFAULT ''"),
            ("exported_pdf_path", "VARCHAR(500) NOT NULL DEFAULT ''"),
        ]
        for col_name, col_def in add_cols:
            if col_name not in cols:
                conn.execute(
                    text(f"ALTER TABLE resume_versions ADD COLUMN {col_name} {col_def}")
                )


def init_db() -> None:
    from app import models  # noqa: F401

    settings.ensure_dirs()
    _safe_migrate_app_settings()
    _safe_migrate_jobs()
    _safe_migrate_job_analyses()
    _safe_migrate_company_intels()
    _safe_migrate_capability_personas()
    _safe_migrate_resumes()
    _safe_migrate_resume_versions()
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        profile = db.get(models.UserProfile, 1)
        if profile is None:
            profile = models.UserProfile(
                id=1,
                education="本科 / 网络与新媒体",
                target_city="深圳",
                current_role="方案策划工程师",
                current_industry="智能硬件",
                salary_min=8000,
                salary_max=12000,
                target_directions_json=json.dumps(
                    ["项目管理", "项目运营", "产品运营", "商务管理", "方案策划"],
                    ensure_ascii=False,
                ),
                strengths_json=json.dumps(
                    ["组织协调", "项目推进", "方案策划", "跨部门沟通", "任务管理"],
                    ensure_ascii=False,
                ),
                preferences="优先双休和五险一金；尽量减少频繁出差；重视晋升空间和长期发展；不希望长期从事纯销售工作",
                profile_version=1,
            )
            db.add(profile)

        app_settings = db.get(models.AppSettings, 1)
        if app_settings is None:
            app_settings = models.AppSettings(
                id=1,
                ai_mode="agent",
                api_base_url=settings.openai_base_url,
                api_key_stored=settings.openai_api_key,
                fast_model=settings.fast_model,
                strong_model=settings.strong_model,
                pii_redaction_enabled=True,
                crawl_max_per_run=12,
                crawl_delay_min_sec=15,
                crawl_delay_max_sec=25,
                prefer_cdp_browser=True,
                cdp_url="http://127.0.0.1:9222",
            )
            db.add(app_settings)

        db.commit()

    _backfill_initial_persona_states()
