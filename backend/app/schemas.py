from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


def ok_response(data: Any, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ok": True,
        "data": data,
        "error": None,
    }
    if meta is not None:
        payload["meta"] = meta
    return payload


class ProfileUpdate(BaseModel):
    education: str = Field(min_length=1, max_length=120)
    target_city: str = Field(min_length=1, max_length=64)
    current_role: str = Field(min_length=1, max_length=120)
    current_industry: str = Field(min_length=1, max_length=120)
    salary_min: int = Field(ge=0, le=500000)
    salary_max: int = Field(ge=0, le=500000)
    target_directions: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    preferences: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def check_salary_range(self) -> ProfileUpdate:
        if self.salary_min > self.salary_max:
            raise ValueError("最低薪资不能高于最高薪资")
        return self


class SettingsUpdate(BaseModel):
    ai_mode: Literal["agent", "openai_compatible", "ollama"]
    api_base_url: str = Field(default="", max_length=500)
    api_key: str | None = Field(default=None, max_length=500)
    clear_api_key: bool = False
    fast_model: str = Field(default="", max_length=120)
    strong_model: str = Field(default="", max_length=120)
    pii_redaction_enabled: bool = True
    crawl_max_per_run: int = Field(ge=1, le=100, default=20)
    crawl_delay_min_sec: int = Field(ge=1, le=120, default=3)
    crawl_delay_max_sec: int = Field(ge=1, le=120, default=8)
    prefer_cdp_browser: bool = True
    cdp_url: str = Field(default="http://127.0.0.1:9222", max_length=200)

    @model_validator(mode="after")
    def check_delay_range(self) -> SettingsUpdate:
        if self.crawl_delay_min_sec > self.crawl_delay_max_sec:
            raise ValueError("最小请求间隔不能大于最大请求间隔")
        return self


class JobActionUpdate(BaseModel):
    status: Literal["none", "favorite", "ignored", "pending_analysis"]
    note: str = Field(default="", max_length=2000)


class JobScreenUpdate(BaseModel):
    screen_status: Literal["manual_rescued", "filtered"]


class JobJdUpdate(BaseModel):
    jd_text: str = Field(min_length=10, max_length=30000)
    hr_active_status: str | None = Field(default=None, max_length=64)


class BossPastePageRequest(BaseModel):
    raw_text: str = Field(min_length=15, max_length=60000)
    source_url: str = Field(default="", max_length=500)


class BossListPasteRequest(BaseModel):
    raw_text: str = Field(min_length=10, max_length=200000)
    default_city: str = Field(default="", max_length=64)
    source_platform: str = Field(default="zhipin", max_length=32)


class RecalibrateRunRequest(BaseModel):
    persona_id: int | None = None
    sync_resume_hash: bool = True
    bump_version: bool = True


class WorkContentBreakdown(BaseModel):
    daily_tasks: list[str] = Field(default_factory=list)
    core_deliverables: list[str] = Field(default_factory=list)
    hidden_reality: str = Field(default="", max_length=1500)
    jd_source: Literal["full_jd", "summary_only"] = "full_jd"


class RequirementMatchItem(BaseModel):
    requirement: str = Field(min_length=1, max_length=500)
    status: Literal["met", "partial", "gap"]
    my_evidence: str = Field(default="", max_length=600)
    advice: str = Field(default="", max_length=600)


class BackupRestoreRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)


class BossSearchRequest(BaseModel):
    keywords: list[str] = Field(min_length=1, max_length=5)
    city: str = Field(default="深圳", max_length=64)
    salary: str = Field(default="", max_length=64)
    experience: str = Field(default="", max_length=64)
    education: str = Field(default="", max_length=64)
    industry: str = Field(default="", max_length=120)
    scale: str = Field(default="", max_length=120)
    stage: str = Field(default="", max_length=120)
    job_type: str = Field(default="", max_length=64)
    welfare: str = Field(default="", max_length=120)
    active: str = Field(default="", max_length=32)
    max_pages: int = Field(default=1, ge=1, le=5)
    max_results: int | None = Field(default=None, ge=1, le=100)
    fetch_details: bool = False
    no_cache: bool = False

    @model_validator(mode="after")
    def clean_keywords(self) -> BossSearchRequest:
        cleaned = [k.strip() for k in self.keywords if k and k.strip()]
        if not cleaned:
            raise ValueError("请至少输入一个有效的搜索关键词")
        self.keywords = cleaned
        return self


class TaskControlRequest(BaseModel):
    action: Literal["pause", "resume", "cancel"]


class ResumeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    raw_text: str = Field(min_length=10, max_length=100000)
    is_primary: bool = False


class ResumeUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    raw_text: str = Field(min_length=10, max_length=100000)
    is_primary: bool = False


class StrengthItem(BaseModel):
    skill: str = Field(min_length=1, max_length=120)
    evidence: str = Field(default="", max_length=500)


class JobFamilyItem(BaseModel):
    family_name: str = Field(min_length=1, max_length=120)
    reason: str = Field(default="", max_length=500)
    search_keywords: list[str] = Field(default_factory=list)


class PersonaUpsert(BaseModel):
    resume_id: int | None = None
    name: str = Field(min_length=1, max_length=120)
    positioning_summary: str = Field(default="", max_length=2000)
    core_strengths: list[StrengthItem] = Field(default_factory=list)
    target_job_families: list[JobFamilyItem] = Field(default_factory=list)
    avoid_red_flags: list[str] = Field(default_factory=list)
    recommended_keywords: list[str] = Field(default_factory=list)
    target_city: str = Field(default="深圳", max_length=64)
    salary_min: int = Field(default=8000, ge=0, le=500000)
    salary_max: int = Field(default=12000, ge=0, le=500000)
    experience_tier: Literal["entry", "junior", "mid", "senior"] = "entry"
    graduation_year: str = Field(default="", max_length=16)
    major_category: Literal["media_biz", "engineering", "tech", "general"] = "general"
    custom_red_flags: list[str] = Field(default_factory=list)
    source_engine: Literal["agent", "openai_compatible", "ollama", "manual"] = "agent"
    activate: bool = True

    @model_validator(mode="after")
    def check_persona_salary(self) -> PersonaUpsert:
        if self.salary_min > self.salary_max:
            raise ValueError("最低薪资不能高于最高薪资")
        return self


class PersonaSettingsUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    target_city: str = Field(min_length=1, max_length=64)
    salary_min: int = Field(ge=0, le=500000)
    salary_max: int = Field(ge=0, le=500000)
    experience_tier: Literal["entry", "junior", "mid", "senior"] = "entry"
    graduation_year: str = Field(default="", max_length=16)
    major_category: Literal["media_biz", "engineering", "tech", "general"] = "general"
    custom_red_flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_salary(self) -> PersonaSettingsUpdate:
        if self.salary_min > self.salary_max:
            raise ValueError("最低薪资不能高于最高薪资")
        return self


class AnalysisIngestItem(BaseModel):
    job_id: int = Field(ge=1)
    persona_id: int | None = None
    salary_score: float | None = Field(default=None, ge=0, le=25)
    growth_score: float | None = Field(default=None, ge=0, le=25)
    match_score: float | None = Field(default=None, ge=0, le=20)
    stability_score: float | None = Field(default=None, ge=0, le=15)
    wlb_score: float | None = Field(default=None, ge=0, le=15)
    recommend_level: str | None = None
    summary: str = Field(default="", max_length=3000)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    interview_questions: list[str] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    work_content: WorkContentBreakdown | None = None
    requirements_matrix: list[RequirementMatchItem] = Field(default_factory=list)
    source_engine: Literal["agent", "openai_compatible", "ollama"] = "agent"


class AnalysisBatchIngest(BaseModel):
    items: list[AnalysisIngestItem] = Field(min_length=1, max_length=50)


class AnalysisTriggerRequest(BaseModel):
    job_ids: list[int] = Field(min_length=1, max_length=50)
    persona_id: int | None = None
    force: bool = False


class PublicFindingItem(BaseModel):
    fact: str = Field(min_length=1, max_length=1000)
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str = Field(default="", max_length=1000)


class ReputationSignalItem(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str = Field(default="", max_length=1000)
    verified: bool = False


class CompanyIntelUpsert(BaseModel):
    company_id: int = Field(ge=1)
    official_facts: list[str] = Field(default_factory=list)
    public_findings: list[PublicFindingItem] = Field(default_factory=list)
    reputation_signals: list[ReputationSignalItem] = Field(default_factory=list)
    risk_alerts: list[str] = Field(default_factory=list)
    unknown_items: list[str] = Field(default_factory=list)
    hr_verify_questions: list[str] = Field(default_factory=list)
    business_model: str = Field(default="", max_length=2000)
    work_environment: str = Field(default="", max_length=2000)
    verdict_light: Literal["green", "yellow", "red"] = "yellow"
    icebreaker_scripts: list[str] = Field(default_factory=list)
    overall_assessment: str = Field(default="", max_length=2000)
    source_engine: Literal["agent", "openai_compatible", "ollama", "manual"] = "agent"


class AgentJobIngestBatch(BaseModel):
    jobs: list[dict[str, Any]] = Field(min_length=1, max_length=100)
    platform: str = Field(default="zhipin", max_length=32)


class AutoCollectUpdate(BaseModel):
    enabled: bool = False
    interval_min: int = Field(ge=30, le=720, default=60)
    per_run: int = Field(ge=1, le=30, default=15)
    daily_cap: int = Field(ge=5, le=120, default=45)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    start_hour: int = Field(ge=0, le=23, default=9)
    end_hour: int = Field(ge=1, le=24, default=21)

    @model_validator(mode="after")
    def check_hours(self) -> AutoCollectUpdate:
        if self.start_hour >= self.end_hour:
            raise ValueError("允许运行开始时段必须早于结束时段")
        if self.per_run > self.daily_cap:
            raise ValueError("单轮条数上限不能大于每日总上限")
        return self


class DailyRecommendUpdate(BaseModel):
    enabled: bool = True
    auto_sync_kb: bool | None = None


class KbSyncRequest(BaseModel):
    job_id: int | None = None


class ResumeChangeHighlight(BaseModel):
    section: str = Field(default="综合调整", max_length=120)
    before_hint: str = Field(default="", max_length=500)
    after_hint: str = Field(default="", max_length=500)
    reason: str = Field(default="", max_length=600)


class ResumeVersionTailorRequest(BaseModel):
    job_id: int = Field(ge=1)
    base_resume_id: int | None = Field(default=None, ge=1)
    persona_id: int | None = Field(default=None, ge=1)
    create_local_draft: bool = False


class DocxSlotPatch(BaseModel):
    slot_id: str = Field(min_length=1, max_length=64)
    original_text: str = Field(default="", max_length=5000)
    new_text: str = Field(max_length=5000)
    reason: str = Field(default="", max_length=600)


class ResumeVersionCreate(BaseModel):
    base_resume_id: int = Field(ge=1)
    job_id: int | None = Field(default=None, ge=1)
    persona_id: int | None = Field(default=None, ge=1)
    version_name: str = Field(min_length=1, max_length=180)
    target_role: str = Field(default="", max_length=160)
    target_company: str = Field(default="", max_length=160)
    tailored_text: str = Field(min_length=10, max_length=100000)
    change_highlights: list[ResumeChangeHighlight] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)
    unmatched_gaps: list[str] = Field(default_factory=list)
    truthfulness_checklist: list[str] = Field(default_factory=list)
    docx_patches: list[DocxSlotPatch] = Field(default_factory=list)
    preserve_original_layout: bool | None = None
    status: Literal["draft", "ready", "archived"] = "draft"
    source_engine: Literal[
        "agent", "openai_compatible", "ollama", "local_rule", "manual"
    ] = "agent"
    note: str = Field(default="", max_length=2000)


class ResumeVersionUpdate(BaseModel):
    version_name: str = Field(min_length=1, max_length=180)
    target_role: str = Field(default="", max_length=160)
    target_company: str = Field(default="", max_length=160)
    tailored_text: str = Field(min_length=10, max_length=100000)
    status: Literal["draft", "ready", "archived"] = "draft"
    note: str = Field(default="", max_length=2000)
    change_highlights: list[ResumeChangeHighlight] | None = None
    matched_keywords: list[str] | None = None
    unmatched_gaps: list[str] | None = None
    truthfulness_checklist: list[str] | None = None
    docx_patches: list[DocxSlotPatch] | None = None
    preserve_original_layout: bool | None = None


DeliveryStatusType = Literal[
    "pending_confirm",
    "greeted",
    "chatting",
    "resume_sent",
    "interview",
    "offer",
    "closed",
    "failed",
]


class DeliveryPrepareRequest(BaseModel):
    job_id: int = Field(ge=1)
    resume_version_id: int | None = Field(default=None, ge=1)
    greeting_message: str = Field(default="", max_length=1000)


class DeliveryUpdateRequest(BaseModel):
    greeting_message: str | None = Field(default=None, max_length=1000)
    resume_version_id: int | None = Field(default=None, ge=1)
    status: DeliveryStatusType | None = None
    note: str | None = Field(default=None, max_length=2000)


class DeliveryConfirmSendRequest(BaseModel):
    greeting_message: str | None = Field(default=None, max_length=1000)
    force_resend: bool = False


class MergeKeywordsRequest(BaseModel):
    keywords: list[str] = Field(min_length=1, max_length=30)
    target: Literal["persona", "auto_collect", "both"] = "auto_collect"
