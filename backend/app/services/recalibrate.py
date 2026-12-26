from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import CapabilityPersona, Job, JobAnalysis, JobPersonaState, Resume
from app.services.screening import get_active_persona, rescreen_jobs_for_persona

_BOSS_CITY_CODES = {
    "全国": "100010000",
    "北京": "101010100",
    "上海": "101020100",
    "广州": "101280100",
    "深圳": "101280600",
    "杭州": "101210100",
    "成都": "101270100",
    "武汉": "101200100",
    "南京": "101190100",
    "苏州": "101190400",
    "西安": "101110100",
    "重庆": "101040100",
    "天津": "101030100",
    "长沙": "101250100",
    "东莞": "101281600",
    "佛山": "101280800",
}

_STOP_TOKENS = {
    "我们", "负责", "参与", "进行", "相关", "能力", "具备", "熟悉", "掌握", "了解",
    "工作", "岗位", "公司", "团队", "部门", "业务", "客户", "用户", "产品", "项目",
    "方案", "运营", "管理", "执行", "推进", "协调", "沟通", "支持", "经验", "优先",
    "以上", "学历", "本科", "专业", "良好", "优秀", "较强", "能够", "完成", "协助",
    "以及", "并且", "或者", "需要", "要求", "包括", "通过", "提升", "优化", "建立",
}

_DOMAIN_LEXICON = (
    "AI", "Agent", "大模型", "LLM", "RAG", "提示词", "Prompt", "知识库", "工作流", "自动化",
    "Python", "SQL", "Excel", "PPT", "Word", "Axure", "Figma", "Visio", "数据分析", "数据看板",
    "BI", "CRM", "SaaS", "ERP", "OA", "B端", "C端", "G端", "售前", "方案策划", "产品运营",
    "用户运营", "内容运营", "活动运营", "销售运营", "项目管理", "招投标", "标书", "需求调研",
    "PRD", "原型设计", "复盘", "SOP", "跨部门", "培训", "话术", "应急", "消防", "硬件",
    "数字化", "私有化", "API", "飞书", "钉钉", "公众号", "小红书", "短视频", "新媒体",
    "转化率", "留存", "增长", "市场推广", "渠道", "竞品分析", "文档撰写", "故障排查", "维保",
)


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _extract_resume_skill_tokens(
    resume_text: str, persona: CapabilityPersona | None
) -> list[str]:
    """纯本地确定性提取简历与画像中的能力关键词（零大模型调用）。"""
    blob_parts = [resume_text or ""]
    if persona is not None:
        blob_parts.append(persona.positioning_summary or "")
        for s in _safe_json(persona.core_strengths_json, []):
            if isinstance(s, dict):
                blob_parts.append(str(s.get("skill") or ""))
                blob_parts.append(str(s.get("evidence") or ""))
        for kw in _safe_json(persona.recommended_keywords_json, []):
            blob_parts.append(str(kw))
    blob = " ".join(blob_parts)
    blob_lower = blob.lower()

    found: list[str] = []
    seen: set[str] = set()

    for term in _DOMAIN_LEXICON:
        if term.lower() in blob_lower and term not in seen:
            seen.add(term)
            found.append(term)

    if persona is not None:
        for kw in _safe_json(persona.recommended_keywords_json, []):
            k = str(kw).strip()
            if 2 <= len(k) <= 12 and k not in _STOP_TOKENS and k not in seen:
                seen.add(k)
                found.append(k)

    # 提取英文技术词（如 Docker/React/FastAPI）
    for tok in re.findall(r"\b[A-Za-z][A-Za-z0-9+#.\-]{1,18}\b", blob):
        if tok.lower() in {"com", "qq", "http", "https", "www", "pdf", "docx", "email", "tel"}:
            continue
        if tok not in seen and len(tok) >= 2:
            seen.add(tok)
            found.append(tok)
            if len(found) >= 40:
                break

    return found[:40]


def _build_boss_search_links(persona: CapabilityPersona | None) -> list[dict[str, str]]:
    if persona is None:
        return []
    city = (persona.target_city or "深圳").strip()
    city_code = _BOSS_CITY_CODES.get(city, "")
    kws = _safe_json(persona.recommended_keywords_json, [])
    if not isinstance(kws, list) or not kws:
        kws = ["解决方案", "产品运营", "项目运营"]
    links: list[dict[str, str]] = []
    for kw in kws[:6]:
        k = str(kw).strip()
        if not k:
            continue
        url = f"https://www.zhipin.com/web/geek/job?query={quote(k)}"
        if city_code:
            url += f"&city={city_code}"
        links.append({"keyword": k, "city": city, "url": url})
    return links


def _build_cold_start_prompt(persona: CapabilityPersona | None) -> str:
    if persona is None:
        return ""
    kws = _safe_json(persona.recommended_keywords_json, [])
    kw_str = "、".join(str(x) for x in kws[:6]) or "方案策划、产品运营"
    city = persona.target_city or "深圳"
    return (
        f"请帮我为当前画像「{persona.name}」执行一次【公网多渠道冷启动补样】。\n"
        f"- 目标城市：{city}｜薪资预期：{persona.salary_min}–{persona.salary_max} 元/月｜经验定位：{persona.experience_tier}\n"
        f"- 建议检索关键词：{kw_str}\n"
        "- 请通过公开招聘网页/企业官网（绕开需登录反爬页面），搜集 15–25 个真实在招岗位，整理为 JSON 数组；\n"
        "- 每条必须标注真实来源链接 source_url、公司名、薪资范围、经验/学历与 JD 摘要（缺失字段留空，严禁编造）；\n"
        "- 完成后直接调用 `POST http://127.0.0.1:8000/api/agent/ingest/jobs` 批量入库并自动触发当前画像硬排雷。"
    )


def get_workspace_health_status(
    db: Session, persona_id: int | None = None
) -> dict[str, Any]:
    """检测当前工作空间是否存在「简历变动漂移」「分析过期」或「冷启动样本不足」。"""
    persona = get_active_persona(db, persona_id)
    if persona is None:
        return {
            "persona_id": None,
            "persona_name": "",
            "resume_id": None,
            "resume_drifted": False,
            "resume_hash_current": "",
            "resume_hash_indexed": "",
            "total_jobs": 0,
            "qualified_count": 0,
            "filtered_count": 0,
            "manual_rescued_count": 0,
            "stale_analyses_count": 0,
            "analyzed_count": 0,
            "needs_cold_start": True,
            "cold_start_threshold": 15,
            "boss_search_links": [],
            "agent_cold_start_prompt": "",
        }

    linked_resume = db.get(Resume, persona.resume_id) if persona.resume_id else None
    current_hash = (linked_resume.content_hash if linked_resume else "") or ""
    indexed_hash = (persona.source_resume_hash or "").strip()
    resume_drifted = bool(
        linked_resume is not None and current_hash and indexed_hash and current_hash != indexed_hash
    )

    states = db.execute(
        select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
    ).scalars().all()
    state_map = {s.job_id: s for s in states}
    jobs = db.execute(select(Job)).scalars().all()

    qualified_count = 0
    filtered_count = 0
    manual_rescued_count = 0
    active_job_ids: set[int] = set()
    job_hash_map: dict[int, str] = {}

    for j in jobs:
        job_hash_map[j.id] = j.content_hash or ""
        st = state_map.get(j.id)
        status = st.screen_status if st is not None else j.screen_status
        if status == "filtered":
            filtered_count += 1
        elif status == "manual_rescued":
            manual_rescued_count += 1
            active_job_ids.add(j.id)
        else:
            qualified_count += 1
            active_job_ids.add(j.id)

    # 统计当前画像下已分析数与过期分析数
    analyses = db.execute(
        select(JobAnalysis).where(JobAnalysis.persona_id == persona.id)
    ).scalars().all()
    latest_by_job: dict[int, JobAnalysis] = {}
    for a in analyses:
        prev = latest_by_job.get(a.job_id)
        if prev is None or (a.id > prev.id):
            latest_by_job[a.job_id] = a

    stale_count = 0
    for jid in active_job_ids:
        a = latest_by_job.get(jid)
        if a is None:
            continue
        is_stale = (
            resume_drifted
            or int(a.persona_version or 0) < int(persona.persona_version or 1)
            or (a.content_hash or "") != job_hash_map.get(jid, "")
        )
        if is_stale:
            stale_count += 1

    cold_start_threshold = 15
    usable_pool = qualified_count + manual_rescued_count
    needs_cold_start = usable_pool < cold_start_threshold

    return {
        "persona_id": persona.id,
        "persona_name": persona.name,
        "persona_version": int(persona.persona_version or 1),
        "resume_id": persona.resume_id,
        "resume_name": linked_resume.name if linked_resume else "",
        "resume_drifted": resume_drifted,
        "resume_hash_current": current_hash[:12],
        "resume_hash_indexed": indexed_hash[:12],
        "total_jobs": len(jobs),
        "qualified_count": qualified_count,
        "filtered_count": filtered_count,
        "manual_rescued_count": manual_rescued_count,
        "analyzed_count": len(latest_by_job),
        "stale_analyses_count": stale_count,
        "needs_cold_start": needs_cold_start,
        "cold_start_threshold": cold_start_threshold,
        "boss_search_links": _build_boss_search_links(persona),
        "agent_cold_start_prompt": _build_cold_start_prompt(persona),
    }


def run_local_recalibration(
    db: Session,
    *,
    persona_id: int | None = None,
    sync_resume_hash: bool = True,
    bump_version: bool = True,
) -> dict[str, Any]:
    """一键执行 1 秒本地二次校对：重跑排雷、对比进出池变动、刷新技能×JD覆盖看板、生成深度复评提示词。"""
    persona = get_active_persona(db, persona_id)
    if persona is None:
        raise ValueError("当前没有激活的优势画像，请先上传简历并建立画像")

    linked_resume = db.get(Resume, persona.resume_id) if persona.resume_id else None
    resume_text = linked_resume.raw_text if linked_resume else ""
    old_hash = (persona.source_resume_hash or "").strip()
    new_hash = (linked_resume.content_hash if linked_resume else "") or old_hash
    hash_changed = bool(old_hash and new_hash and old_hash != new_hash)

    # 1. 记录校对前的状态快照
    prev_states = {
        s.job_id: s.screen_status
        for s in db.execute(
            select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
        ).scalars()
    }

    old_version = int(persona.persona_version or 1)
    if bump_version:
        persona.persona_version = old_version + 1
    if sync_resume_hash and linked_resume is not None:
        persona.source_resume_hash = linked_resume.content_hash
    db.commit()
    db.refresh(persona)

    # 2. 重跑全库确定性排雷（保留 manual_rescued）
    rescreen_counts = rescreen_jobs_for_persona(db, persona)

    # 3. 统计变动明细
    jobs = (
        db.execute(select(Job).options(joinedload(Job.company)))
        .unique()
        .scalars()
        .all()
    )
    new_states = {
        s.job_id: s
        for s in db.execute(
            select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
        ).scalars()
    }

    newly_qualified: list[dict[str, Any]] = []
    newly_filtered: list[dict[str, Any]] = []
    kept_qualified = 0
    kept_filtered = 0

    for j in jobs:
        old_s = prev_states.get(j.id, "qualified")
        ns_obj = new_states.get(j.id)
        new_s = ns_obj.screen_status if ns_obj is not None else j.screen_status
        company_name = j.company.name if j.company else ""
        if old_s == "filtered" and new_s in ("qualified", "manual_rescued"):
            newly_qualified.append({"id": j.id, "title": j.title, "company": company_name, "salary": j.salary_raw})
        elif old_s != "filtered" and new_s == "filtered":
            reasons = _safe_json(ns_obj.filter_reasons_json if ns_obj else "[]", [])
            newly_filtered.append(
                {
                    "id": j.id,
                    "title": j.title,
                    "company": company_name,
                    "salary": j.salary_raw,
                    "reason": reasons[0] if reasons else "",
                }
            )
        elif new_s == "filtered":
            kept_filtered += 1
        else:
            kept_qualified += 1

    # 4. 技能×JD 关键词覆盖度变动看板（纯本地规则，<1s）
    skill_tokens = _extract_resume_skill_tokens(resume_text, persona)
    coverage_board: list[dict[str, Any]] = []
    for j in jobs:
        ns_obj = new_states.get(j.id)
        if ns_obj is not None and ns_obj.screen_status == "filtered":
            continue
        job_blob = f"{j.title} {j.jd_text} {' '.join(_safe_json(j.welfare_tags_json, []))}".lower()
        matched_tokens = [t for t in skill_tokens if t.lower() in job_blob]
        jd_domain_terms = [t for t in _DOMAIN_LEXICON if t.lower() in job_blob]
        missing_terms = [t for t in jd_domain_terms if t not in matched_tokens][:6]
        denom = max(1, len(jd_domain_terms))
        coverage_pct = round(min(100.0, (len(set(matched_tokens) & set(jd_domain_terms)) / denom) * 100.0), 1)
        if not jd_domain_terms:
            coverage_pct = 50.0 if matched_tokens else 20.0
        coverage_board.append(
            {
                "job_id": j.id,
                "title": j.title,
                "company": j.company.name if j.company else "",
                "salary_raw": j.salary_raw,
                "has_full_jd": len((j.jd_text or "").strip()) >= 120,
                "coverage_pct": coverage_pct,
                "matched_skills": matched_tokens[:8],
                "missing_jd_terms": missing_terms,
            }
        )
    coverage_board.sort(key=lambda x: (x["coverage_pct"], x["has_full_jd"]), reverse=True)

    # 5. 生成 top 10 深度 AI 复评提示词（供 Agent 协同可选深评）
    top_for_eval = coverage_board[:10]
    job_lines = "\n".join(
        f"- [#{item['job_id']}] {item['title']} · {item['company']}（{item['salary_raw']}，本地关键词覆盖 {item['coverage_pct']}%）"
        for item in top_for_eval
    )
    agent_re_eval_prompt = (
        f"我的简历/画像「{persona.name}」已更新至 v{persona.persona_version}（本地二次校对已完成）。\n"
        "请只对以下 Top 候选岗位重新进行 5 维深度匹配打分，重点标注因简历更新后新满足或新暴露的能力缺口：\n"
        f"{job_lines}\n"
        "要求：\n"
        "1. 严格区分官方/JD 已知事实与缺失信息，不编造岗位职责；\n"
        "2. 逐条调用 `POST http://127.0.0.1:8000/api/agent/ingest/analyses` 写回最新评估结果（自动按新 `persona_version` 落库，不覆盖历史记录）。"
    ) if top_for_eval else ""

    health = get_workspace_health_status(db, persona.id)
    return {
        "persona_id": persona.id,
        "persona_name": persona.name,
        "old_version": old_version,
        "new_version": int(persona.persona_version or 1),
        "resume_hash_changed": hash_changed,
        "synced_resume_hash": (persona.source_resume_hash or "")[:12],
        "rescreen_counts": rescreen_counts,
        "diff": {
            "newly_qualified_count": len(newly_qualified),
            "newly_filtered_count": len(newly_filtered),
            "kept_qualified_count": kept_qualified,
            "kept_filtered_count": kept_filtered,
            "newly_qualified": newly_qualified[:20],
            "newly_filtered": newly_filtered[:20],
        },
        "skill_tokens_count": len(skill_tokens),
        "skill_tokens_sample": skill_tokens[:16],
        "coverage_board": coverage_board[:25],
        "agent_re_eval_prompt": agent_re_eval_prompt,
        "workspace_health": health,
    }
