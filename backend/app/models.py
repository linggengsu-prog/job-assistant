from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserProfile(Base):
    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    education: Mapped[str] = mapped_column(String(120), default="本科 / 网络与新媒体")
    target_city: Mapped[str] = mapped_column(String(64), default="深圳")
    current_role: Mapped[str] = mapped_column(String(120), default="方案策划工程师")
    current_industry: Mapped[str] = mapped_column(String(120), default="应急装备")
    salary_min: Mapped[int] = mapped_column(Integer, default=8000)
    salary_max: Mapped[int] = mapped_column(Integer, default=12000)
    target_directions_json: Mapped[str] = mapped_column(Text, default="[]")
    strengths_json: Mapped[str] = mapped_column(Text, default="[]")
    preferences: Mapped[str] = mapped_column(Text, default="")
    profile_version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    ai_mode: Mapped[str] = mapped_column(String(32), default="agent")
    api_base_url: Mapped[str] = mapped_column(String(500), default="")
    api_key_stored: Mapped[str] = mapped_column(Text, default="")
    fast_model: Mapped[str] = mapped_column(String(120), default="")
    strong_model: Mapped[str] = mapped_column(String(120), default="")
    pii_redaction_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    crawl_max_per_run: Mapped[int] = mapped_column(Integer, default=20)
    crawl_delay_min_sec: Mapped[int] = mapped_column(Integer, default=3)
    crawl_delay_max_sec: Mapped[int] = mapped_column(Integer, default=8)
    prefer_cdp_browser: Mapped[bool] = mapped_column(Boolean, default=True)
    cdp_url: Mapped[str] = mapped_column(String(200), default="http://127.0.0.1:9222")
    # 安全低频自动扩样器（默认关闭，仅抓列表不抓详情，遇风控自动熔断）
    auto_collect_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_collect_interval_min: Mapped[int] = mapped_column(Integer, default=60)
    auto_collect_per_run: Mapped[int] = mapped_column(Integer, default=5)
    auto_collect_daily_cap: Mapped[int] = mapped_column(Integer, default=20)
    auto_collect_keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    auto_collect_start_hour: Mapped[int] = mapped_column(Integer, default=9)
    auto_collect_end_hour: Mapped[int] = mapped_column(Integer, default=21)
    auto_collect_cursor: Mapped[int] = mapped_column(Integer, default=0)
    auto_collect_today_date: Mapped[str] = mapped_column(String(16), default="")
    auto_collect_today_count: Mapped[int] = mapped_column(Integer, default=0)
    auto_collect_last_run_at: Mapped[str] = mapped_column(String(64), default="")
    auto_collect_last_status: Mapped[str] = mapped_column(Text, default="")
    # 每日首次打开自动补跑 BOSS 最推荐（每天严格最多 1 次，仅列表不拉详情）
    daily_recommend_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_recommend_last_date: Mapped[str] = mapped_column(String(16), default="")
    daily_recommend_last_run_at: Mapped[str] = mapped_column(String(64), default="")
    daily_recommend_last_status: Mapped[str] = mapped_column(Text, default="")
    daily_recommend_job_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    daily_recommend_auto_sync_kb: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_recommend_last_kb_sync_at: Mapped[str] = mapped_column(String(64), default="")
    daily_recommend_last_kb_sync_summary: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    scale: Mapped[str] = mapped_column(String(64), default="")
    industry: Mapped[str] = mapped_column(String(120), default="")
    stage: Mapped[str] = mapped_column(String(64), default="")
    city: Mapped[str] = mapped_column(String(64), default="")
    info_source: Mapped[str] = mapped_column(String(64), default="official_boss")
    extra_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    jobs: Mapped[list[Job]] = relationship(back_populates="company")
    intel: Mapped[CompanyIntel | None] = relationship(
        back_populates="company", uselist=False, cascade="all, delete-orphan"
    )


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    file_name: Mapped[str] = mapped_column(String(255), default="")
    file_type: Mapped[str] = mapped_column(String(32), default="text")
    raw_text: Mapped[str] = mapped_column(Text, default="")
    content_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    original_file_path: Mapped[str] = mapped_column(String(500), default="")
    original_file_ext: Mapped[str] = mapped_column(String(16), default="")
    docx_slots_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    personas: Mapped[list[CapabilityPersona]] = relationship(
        back_populates="resume", cascade="all, delete-orphan"
    )
    versions: Mapped[list[ResumeVersion]] = relationship(
        back_populates="base_resume", cascade="all, delete-orphan"
    )


class CapabilityPersona(Base):
    __tablename__ = "capability_personas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    positioning_summary: Mapped[str] = mapped_column(Text, default="")
    core_strengths_json: Mapped[str] = mapped_column(Text, default="[]")
    target_job_families_json: Mapped[str] = mapped_column(Text, default="[]")
    avoid_red_flags_json: Mapped[str] = mapped_column(Text, default="[]")
    recommended_keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    # 专属工作空间筛选参数（实现多简历/多求职者彻底隔离）
    target_city: Mapped[str] = mapped_column(String(64), default="深圳")
    salary_min: Mapped[int] = mapped_column(Integer, default=8000)
    salary_max: Mapped[int] = mapped_column(Integer, default=12000)
    experience_tier: Mapped[str] = mapped_column(String(32), default="entry")
    graduation_year: Mapped[str] = mapped_column(String(16), default="")
    major_category: Mapped[str] = mapped_column(String(32), default="general")
    custom_red_flags_json: Mapped[str] = mapped_column(Text, default="[]")
    persona_version: Mapped[int] = mapped_column(Integer, default=1)
    source_resume_hash: Mapped[str] = mapped_column(String(64), default="")
    source_engine: Mapped[str] = mapped_column(String(32), default="agent")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    resume: Mapped[Resume | None] = relationship(back_populates="personas")
    job_states: Mapped[list[JobPersonaState]] = relationship(
        back_populates="persona", cascade="all, delete-orphan"
    )


class CompanyIntel(Base):
    __tablename__ = "company_intels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="none", index=True)
    official_facts_json: Mapped[str] = mapped_column(Text, default="[]")
    public_findings_json: Mapped[str] = mapped_column(Text, default="[]")
    reputation_signals_json: Mapped[str] = mapped_column(Text, default="[]")
    risk_alerts_json: Mapped[str] = mapped_column(Text, default="[]")
    unknown_items_json: Mapped[str] = mapped_column(Text, default="[]")
    hr_verify_questions_json: Mapped[str] = mapped_column(Text, default="[]")
    business_model: Mapped[str] = mapped_column(Text, default="")
    work_environment: Mapped[str] = mapped_column(Text, default="")
    verdict_light: Mapped[str] = mapped_column(String(16), default="yellow")
    icebreaker_scripts_json: Mapped[str] = mapped_column(Text, default="[]")
    overall_assessment: Mapped[str] = mapped_column(Text, default="")
    source_engine: Mapped[str] = mapped_column(String(32), default="agent")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    company: Mapped[Company] = relationship(back_populates="intel")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index(
            "uq_jobs_platform_encrypt_id",
            "platform",
            "encrypt_job_id",
            unique=True,
            sqlite_where=text("encrypt_job_id IS NOT NULL AND encrypt_job_id != ''"),
        ),
        Index(
            "uq_jobs_platform_security_id",
            "platform",
            "security_id",
            unique=True,
            sqlite_where=text("security_id IS NOT NULL AND security_id != ''"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), default="zhipin", index=True)
    encrypt_job_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    security_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    lid: Mapped[str | None] = mapped_column(String(256), nullable=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    city: Mapped[str] = mapped_column(String(64), default="", index=True)
    district: Mapped[str] = mapped_column(String(64), default="")
    salary_raw: Mapped[str] = mapped_column(String(64), default="")
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    education: Mapped[str] = mapped_column(String(64), default="")
    experience: Mapped[str] = mapped_column(String(64), default="")
    welfare_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    jd_text: Mapped[str] = mapped_column(Text, default="")
    hr_name: Mapped[str] = mapped_column(String(64), default="")
    hr_title: Mapped[str] = mapped_column(String(120), default="")
    hr_active_status: Mapped[str] = mapped_column(String(64), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    published_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    screen_status: Mapped[str] = mapped_column(String(24), default="qualified", index=True)
    filter_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    raw_json: Mapped[str] = mapped_column(Text, default="{}")
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    company: Mapped[Company | None] = relationship(back_populates="jobs")
    analyses: Mapped[list[JobAnalysis]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    action: Mapped[JobAction | None] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    persona_states: Mapped[list[JobPersonaState]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    resume_versions: Mapped[list[ResumeVersion]] = relationship(
        back_populates="job"
    )
    deliveries: Mapped[list[DeliveryRecord]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class ResumeVersion(Base):
    """V2.0 定制版简历：基于真实原版简历针对特定目标岗位生成，支持 Diff、人工微调与导出。"""

    __tablename__ = "resume_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    base_resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), index=True
    )
    persona_id: Mapped[int | None] = mapped_column(
        ForeignKey("capability_personas.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    version_name: Mapped[str] = mapped_column(String(180))
    target_role: Mapped[str] = mapped_column(String(160), default="")
    target_company: Mapped[str] = mapped_column(String(160), default="")
    tailored_text: Mapped[str] = mapped_column(Text, default="")
    change_highlights_json: Mapped[str] = mapped_column(Text, default="[]")
    matched_keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    unmatched_gaps_json: Mapped[str] = mapped_column(Text, default="[]")
    truthfulness_checklist_json: Mapped[str] = mapped_column(Text, default="[]")
    docx_patches_json: Mapped[str] = mapped_column(Text, default="[]")
    preserve_original_layout: Mapped[bool] = mapped_column(Boolean, default=False)
    exported_docx_path: Mapped[str] = mapped_column(String(500), default="")
    exported_pdf_path: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    source_engine: Mapped[str] = mapped_column(String(32), default="agent")
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    base_resume: Mapped[Resume] = relationship(back_populates="versions")
    job: Mapped[Job | None] = relationship(back_populates="resume_versions")


class DeliveryRecord(Base):
    """V2.1 人工确认投递队列与全生命周期进度记录。"""

    __tablename__ = "delivery_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), index=True
    )
    persona_id: Mapped[int | None] = mapped_column(
        ForeignKey("capability_personas.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resume_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="pending_confirm", index=True)
    greeting_message: Mapped[str] = mapped_column(Text, default="")
    attachment_docx_path: Mapped[str] = mapped_column(String(500), default="")
    attachment_pdf_path: Mapped[str] = mapped_column(String(500), default="")
    boss_greet_result_json: Mapped[str] = mapped_column(Text, default="{}")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    job: Mapped[Job] = relationship(back_populates="deliveries")
    resume_version: Mapped[ResumeVersion | None] = relationship()


class JobPersonaState(Base):
    """按画像隔离的主观决策状态：排雷结果、收藏、忽略、待分析队列与备注。"""

    __tablename__ = "job_persona_states"
    __table_args__ = (
        UniqueConstraint("job_id", "persona_id", name="uq_job_persona_state"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), index=True
    )
    persona_id: Mapped[int] = mapped_column(
        ForeignKey("capability_personas.id", ondelete="CASCADE"), index=True
    )
    screen_status: Mapped[str] = mapped_column(
        String(24), default="qualified", index=True
    )
    filter_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    action_status: Mapped[str] = mapped_column(String(32), default="none", index=True)
    action_note: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    job: Mapped[Job] = relationship(back_populates="persona_states")
    persona: Mapped[CapabilityPersona] = relationship(back_populates="job_states")


class JobAnalysis(Base):
    __tablename__ = "job_analyses"
    __table_args__ = (
        UniqueConstraint(
            "job_id",
            "content_hash",
            "profile_version",
            "persona_id",
            "persona_version",
            name="uq_analysis_cache_key_v2",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), index=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    profile_version: Mapped[int] = mapped_column(Integer, index=True)
    persona_id: Mapped[int] = mapped_column(Integer, default=0, index=True)
    persona_version: Mapped[int] = mapped_column(Integer, default=0)
    persona_name: Mapped[str] = mapped_column(String(120), default="")

    salary_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    growth_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    stability_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    wlb_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    total_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    completeness_pct: Mapped[float] = mapped_column(Float, default=0.0)
    recommend_level: Mapped[str] = mapped_column(String(32), default="建议了解")
    summary: Mapped[str] = mapped_column(Text, default="")
    strengths_json: Mapped[str] = mapped_column(Text, default="[]")
    weaknesses_json: Mapped[str] = mapped_column(Text, default="[]")
    risks_json: Mapped[str] = mapped_column(Text, default="[]")
    interview_questions_json: Mapped[str] = mapped_column(Text, default="[]")
    unknown_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    work_content_json: Mapped[str] = mapped_column(Text, default="{}")
    requirements_matrix_json: Mapped[str] = mapped_column(Text, default="[]")
    source_engine: Mapped[str] = mapped_column(String(32), default="agent")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped[Job] = relationship(back_populates="analyses")


class JobAction(Base):
    __tablename__ = "job_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="none", index=True)
    note: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    job: Mapped[Job] = relationship(back_populates="action")


class SearchTask(Base):
    __tablename__ = "search_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_type: Mapped[str] = mapped_column(String(32), default="search")
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    params_json: Mapped[str] = mapped_column(Text, default="{}")
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    processed_count: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    events: Mapped[list[TaskEvent]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class TaskEvent(Base):
    __tablename__ = "task_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("search_tasks.id", ondelete="CASCADE"), index=True
    )
    step: Mapped[str] = mapped_column(String(64), default="")
    level: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text, default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    task: Mapped[SearchTask] = relationship(back_populates="events")
