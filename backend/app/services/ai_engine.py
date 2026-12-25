from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.errors import AppError
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    Job,
    JobAnalysis,
    Resume,
    UserProfile,
)
from app.services.pii import redact_pii, restore_pii


def _safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _extract_json_object(content: str) -> dict[str, Any]:
    text = (content or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    raise AppError(502, "LLM_INVALID_JSON", "外部模型未返回合法的 JSON 对象")


def build_persona_agent_prompt(resume: Resume, profile: UserProfile | None) -> str:
    city = profile.target_city if profile else "深圳"
    sal_min = profile.salary_min if profile else 8000
    sal_max = profile.salary_max if profile else 12000
    prefs = profile.preferences if profile else ""
    return (
        f"请读取我本地求职系统中的简历 #{resume.id}（名称：{resume.name}），"
        f"调用 GET http://127.0.0.1:8000/api/resumes/{resume.id} 获取原文，"
        f"结合我的目标条件（城市：{city}，期望薪资：{sal_min}-{sal_max} 元/月，偏好：{prefs}），"
        "严禁虚构任何未出现在简历里的经历或数据，提炼一份结构化《优势能力画像》：\n"
        "1. core_strengths：每项含 skill 与简历原文中的真实 evidence；\n"
        "2. target_job_families：不局限于当前职称，反推 3-5 个可迁移岗位族（含 family_name / reason / search_keywords）；\n"
        "3. recommended_keywords：适合直接去 BOSS 搜索的关键词列表；\n"
        "4. avoid_red_flags：结合偏好提炼的排雷红线。\n"
        "最后调用 POST http://127.0.0.1:8000/api/agent/ingest/persona 保存并设为当前激活画像（activate=true）。"
    )


def build_analysis_agent_prompt(
    jobs: list[Job],
    profile: UserProfile | None,
    persona: CapabilityPersona | None,
) -> str:
    ids = ", ".join(str(j.id) for j in jobs)
    persona_desc = (
        f"使用激活画像 #{persona.id}（{persona.name}）"
        if persona
        else "使用当前求职档案（尚未绑定优势画像）"
    )
    city = profile.target_city if profile else "深圳"
    return (
        f"请对本地求职系统中岗位 ID [{ids}] 进行五维结构化匹配评估（{persona_desc}，目标城市 {city}）。\n"
        "先调用 GET http://127.0.0.1:8000/api/agent/pending 查看待分析岗位全文与画像详情；"
        "评分规则：薪资待遇(25)、职业发展(25)、岗位匹配(20)、工作稳定性(15)、工作生活平衡(15)。"
        "JD 未披露的维度必须传 null（不要强扣 0 分），并在 unknown_fields 与 interview_questions 中标明。\n"
        "评估完成后调用 POST http://127.0.0.1:8000/api/agent/ingest/analyses 批量写入数据库。"
    )


def build_company_intel_agent_prompt(company: Company, jobs: list[Job]) -> str:
    job_titles = "、".join(j.title for j in jobs[:3])
    return (
        f"请联网调研目标公司「{company.name}」（company_id={company.id}，关联岗位：{job_titles or '见系统'}）的真实背景与口碑。\n"
        "严格要求分信源记录，绝不凭记忆编造注册资本、诉讼或员工评价：\n"
        "1. official_facts：整理 BOSS 公开页已知信息（规模/行业/融资）；\n"
        "2. public_findings：每条包含 fact、source_name、source_url（必须是真实可访问出处链接）；\n"
        "3. reputation_signals：公开员工评价/行业讨论（标注来源与链接，注明未经证实）；\n"
        "4. risk_alerts / unknown_items / hr_verify_questions：查不到的工商/加班/出差情况一律标为未知并转为面试确认问题。\n"
        "调研完成后调用 POST http://127.0.0.1:8000/api/agent/ingest/company-intel 写入系统。"
    )


async def call_external_json_llm(
    app_settings: AppSettings,
    *,
    system_prompt: str,
    user_prompt: str,
    use_strong: bool = True,
) -> dict[str, Any]:
    if app_settings.ai_mode == "agent":
        raise AppError(400, "AGENT_MODE_ACTIVE", "当前为 Agent 协同模式，未启用外接 API")

    base_url = (app_settings.api_base_url or "").strip().rstrip("/")
    if not base_url:
        raise AppError(400, "MISSING_API_BASE_URL", "请先在系统设置中填写 API Base URL")

    if app_settings.ai_mode == "openai_compatible" and not app_settings.api_key_stored:
        raise AppError(400, "MISSING_API_KEY", "请先在系统设置中填写 API Key")

    model = (
        app_settings.strong_model if use_strong else app_settings.fast_model
    ) or app_settings.strong_model or app_settings.fast_model
    if not model:
        raise AppError(400, "MISSING_MODEL", "请先在系统设置中填写模型名称")

    mapping: dict[str, str] = {}
    safe_user_prompt = user_prompt
    if app_settings.pii_redaction_enabled and app_settings.ai_mode == "openai_compatible":
        safe_user_prompt, mapping = redact_pii(user_prompt)

    headers = {"Content-Type": "application/json"}
    if app_settings.api_key_stored:
        headers["Authorization"] = f"Bearer {app_settings.api_key_stored}"

    body = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": safe_user_prompt},
        ],
    }

    endpoint = f"{base_url}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(endpoint, headers=headers, json=body)
    except httpx.HTTPError as exc:
        raise AppError(502, "LLM_NETWORK_ERROR", f"调用外部模型接口失败：{exc}") from exc

    if resp.status_code >= 400:
        raise AppError(
            502,
            "LLM_HTTP_ERROR",
            f"外部模型返回 HTTP {resp.status_code}：{resp.text[:240]}",
        )

    try:
        raw_content = resp.json()["choices"][0]["message"]["content"]
    except Exception as exc:
        raise AppError(502, "LLM_RESPONSE_FORMAT", "外部模型响应缺少 choices[0].message.content") from exc

    if mapping:
        raw_content = restore_pii(raw_content, mapping)
    return _extract_json_object(raw_content)


async def extract_persona_via_api(
    app_settings: AppSettings, resume: Resume, profile: UserProfile | None
) -> dict[str, Any]:
    system_prompt = (
        "你是资深职业规划与人才画像顾问。只依据简历真实原文提炼《优势能力画像》，严禁虚构经历。"
        "必须只输出严格 JSON 对象，包含字段："
        '{"name": "...", "positioning_summary": "...", '
        '"core_strengths": [{"skill": "...", "evidence": "..."}], '
        '"target_job_families": [{"family_name": "...", "reason": "...", "search_keywords": ["..."]}], '
        '"avoid_red_flags": ["..."], "recommended_keywords": ["..."]}'
    )
    user_prompt = (
        f"目标城市：{profile.target_city if profile else '深圳'}\n"
        f"期望薪资：{profile.salary_min if profile else 8000}-{profile.salary_max if profile else 12000} 元/月\n"
        f"求职偏好：{profile.preferences if profile else ''}\n\n"
        f"简历原文：\n{resume.raw_text[:12000]}"
    )
    return await call_external_json_llm(
        app_settings, system_prompt=system_prompt, user_prompt=user_prompt, use_strong=True
    )


async def analyze_job_via_api(
    app_settings: AppSettings,
    job: Job,
    profile: UserProfile | None,
    persona: CapabilityPersona | None,
) -> dict[str, Any]:
    system_prompt = (
        "你是严谨的求职匹配评估顾问。依据真实 JD 与用户画像做五维百分制评估。"
        "维度满分：salary_score(25)、growth_score(25)、match_score(20)、stability_score(15)、wlb_score(15)。"
        "JD 未披露的信息必须填 null，绝不强扣 0 分或编造企业信息。"
        "必须只输出严格 JSON 对象："
        '{"salary_score": 20|null, "growth_score": null, "match_score": 16|null, '
        '"stability_score": null, "wlb_score": null, "summary": "...", '
        '"strengths": ["..."], "weaknesses": ["..."], "risks": ["..."], '
        '"interview_questions": ["..."], "unknown_fields": ["..."]}'
    )
    persona_block = (
        json.dumps(
            {
                "name": persona.name,
                "positioning_summary": persona.positioning_summary,
                "core_strengths": _safe_json_loads(persona.core_strengths_json, []),
                "avoid_red_flags": _safe_json_loads(persona.avoid_red_flags_json, []),
            },
            ensure_ascii=False,
        )
        if persona
        else "无激活画像，请参考基础求职档案"
    )
    user_prompt = (
        f"求职档案：城市={profile.target_city if profile else '深圳'}, "
        f"薪资期望={profile.salary_min if profile else 8000}-{profile.salary_max if profile else 12000}, "
        f"偏好={profile.preferences if profile else ''}\n"
        f"优势画像：{persona_block}\n\n"
        f"目标岗位：{job.title}\n"
        f"公司：{job.company.name if job.company else '未知'}（规模={job.company.scale if job.company else '未知'}，行业={job.company.industry if job.company else '未知'}）\n"
        f"薪资：{job.salary_raw} | 地点：{job.city} {job.district} | 经验：{job.experience} | 学历：{job.education}\n"
        f"福利标签：{job.welfare_tags_json}\n"
        f"JD 原文：\n{(job.jd_text or '暂无完整 JD')[:6000]}"
    )
    return await call_external_json_llm(
        app_settings, system_prompt=system_prompt, user_prompt=user_prompt, use_strong=True
    )


def build_resume_tailor_agent_prompt(
    resume: Resume,
    job: Job,
    analysis: JobAnalysis | None,
    persona: CapabilityPersona | None,
) -> str:
    company_name = job.company.name if job.company else "目标公司"
    score_hint = f"{analysis.total_score:.1f}分" if analysis else "尚未评估"
    has_docx = (
        bool(getattr(resume, "original_file_path", ""))
        and (getattr(resume, "original_file_ext", "") or "").lower() == "docx"
    )
    docx_hint = (
        "（检测到该基础简历已存档 Word 原件 `.docx`：context 中会返回 `docx_slots` 列表，"
        "标明 `locked=true` 的姓名/联系方式/公司名/时间/学历槽位严禁修改，"
        "可在入库时一并提交 `docx_patches` 达成 100% 保留原版排版与照片的原位改写）"
        if has_docx
        else ""
    )
    return (
        f"请为我定向定制一份投递给「{company_name} · {job.title}」（job_id={job.id}，当前评分：{score_hint}）的简历版本。{docx_hint}\n"
        f"1. 先调用 GET http://127.0.0.1:8000/api/resume-versions/context/{job.id}?base_resume_id={resume.id} "
        "获取真实原版简历全文、完整 JD、五维评估与入职要求对照矩阵。\n"
        "2. 严格遵守【零编造红线】：严禁虚构任何未出现在原简历中的公司、时间段、学历、项目经历、工具或数字指标；"
        "只能重排亮点顺序、贴合 JD 术语表达、用 STAR 结构凝练真实成果；缺失的能力一律写入 unmatched_gaps，绝不硬塞进简历。\n"
        "3. 输出格式规范（便于系统一键导出漂亮 Word/PDF）：顶部 3 行依次为「姓名 / 意向副标题 / 联系方式」，"
        "正文章节使用 `【模块名】` 独占一行，条目使用 `- 加粗前导词：具体内容` 格式。\n"
        "4. 完成后调用 POST http://127.0.0.1:8000/api/agent/ingest/resume-version 写入数据库，"
        f"字段包含 base_resume_id={resume.id}, job_id={job.id}, persona_id={persona.id if persona else 'null'}, "
        "version_name, target_role, target_company, tailored_text, change_highlights, matched_keywords, unmatched_gaps, truthfulness_checklist, docx_patches(可选), source_engine='agent', status='draft'。"
    )


async def tailor_resume_via_api(
    app_settings: AppSettings,
    resume: Resume,
    job: Job,
    analysis: JobAnalysis | None,
    persona: CapabilityPersona | None,
) -> dict[str, Any]:
    company_name = job.company.name if job.company else "目标公司"
    system_prompt = (
        "你是极度严谨的中文资深简历优化顾问。你的第一铁律是【严禁虚构】：绝不能编造原简历里没有的公司、时间、学历、证书、项目或任何数字指标。"
        "你只能基于真实原简历做：亮点重排、贴合目标 JD 术语、提炼 STAR 句式、优化头部定位副标题；"
        "JD 中要求但原简历确实没有的能力，必须如实放进 unmatched_gaps。\n"
        "tailored_text 格式要求：顶部 3 行为姓名/副标题/联系方式，章节用【模块名】独占一行，要点用 `- 前导词：内容`。\n"
        "必须只输出严格 JSON 对象：\n"
        '{"version_name": "...", "tailored_text": "...", '
        '"change_highlights": [{"section": "...", "before_hint": "...", "after_hint": "...", "reason": "..."}], '
        '"matched_keywords": ["..."], "unmatched_gaps": ["..."], "truthfulness_checklist": ["..."]}'
    )
    matrix_json = analysis.requirements_matrix_json if analysis else "[]"
    persona_line = f"激活画像：{persona.name} — {persona.positioning_summary}" if persona else "未绑定画像"
    user_prompt = (
        f"目标公司：{company_name}\n"
        f"目标岗位：{job.title}\n"
        f"薪资/地点：{job.salary_raw} | {job.city} {job.district}\n"
        f"{persona_line}\n\n"
        f"目标岗位 JD：\n{(job.jd_text or '暂无完整 JD')[:6000]}\n\n"
        f"已分析入职要求对照矩阵：\n{matrix_json[:3000]}\n\n"
        f"原始真实简历：\n{(resume.raw_text or '')[:12000]}"
    )
    return await call_external_json_llm(
        app_settings, system_prompt=system_prompt, user_prompt=user_prompt, use_strong=True
    )


_COMMON_DOMAIN_TERMS = [
    "AI", "大模型", "LLM", "Agent", "知识库", "提示词", "RAG", "工作流",
    "售前", "解决方案", "方案", "需求", "竞品", "演示", "POC", "标书", "手册",
    "产品运营", "项目运营", "项目管理", "销售运营", "客户", "沟通", "协调", "推进",
    "复盘", "数据", "报表", "报告", "模板", "台账", "闭环", "流程", "培训",
    "Excel", "PPT", "Word", "SQL", "Python", "B端", "SaaS", "交付", "实施",
    "推广", "策划", "展会", "现场", "话术", "直播", "短视频", "新媒体", "转化",
    "技术", "参数", "维保", "排障", "答疑",
]


def _extract_job_keywords(job: Job, analysis: JobAnalysis | None) -> list[str]:
    blob_parts = [job.title or "", job.jd_text or ""]
    if analysis:
        blob_parts.append(analysis.summary or "")
        blob_parts.extend(_safe_json_loads(analysis.strengths_json, []))
    blob = " ".join(blob_parts)
    blob_low = blob.lower()

    found: list[str] = []
    for term in _COMMON_DOMAIN_TERMS:
        if term.lower() in blob_low and term not in found:
            found.append(term)
    return found[:18]


def build_local_tailor_draft(
    resume: Resume,
    job: Job,
    analysis: JobAnalysis | None,
    persona: CapabilityPersona | None,
) -> dict[str, Any]:
    """零编造纯本地规则对齐初稿：不改动任何事实与数字，仅做意向聚焦与章节内要点优先级重排。"""
    raw_text = (resume.raw_text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    company_name = job.company.name if job.company else "目标公司"
    jd_keywords = _extract_job_keywords(job, analysis)
    resume_low = raw_text.lower()

    matched_keywords = [kw for kw in jd_keywords if kw.lower() in resume_low]
    gap_keywords = [kw for kw in jd_keywords if kw.lower() not in resume_low]

    unmatched_gaps: list[str] = []
    if analysis:
        for row in _safe_json_loads(analysis.requirements_matrix_json, []):
            if isinstance(row, dict) and row.get("status") in ("gap", "partial"):
                req = str(row.get("requirement", "")).strip()
                adv = str(row.get("advice", "")).strip()
                label = "硬性缺口" if row.get("status") == "gap" else "部分契合"
                if req:
                    unmatched_gaps.append(
                        f"[{label}] {req}" + (f"（建议：{adv}）" if adv else "")
                    )
    if not unmatched_gaps and gap_keywords:
        unmatched_gaps = [f"JD 提及但原简历未体现关键词：{kw}" for kw in gap_keywords[:8]]

    lines = raw_text.split("\n")
    reordered_lines: list[str] = []
    change_highlights: list[dict[str, str]] = []

    # 1) 顶部聚焦副标题（保留姓名与联系方式原封不动）
    sec_re = re.compile(r"^【\s*(.+?)\s*】\s*$")
    bullet_re = re.compile(r"^[-•*]\s+")
    first_sec_idx = next(
        (idx for idx, ln in enumerate(lines) if sec_re.match(ln.strip())), len(lines)
    )
    header_block = [ln for ln in lines[:first_sec_idx] if ln.strip()]
    if len(header_block) >= 2:
        old_headline = header_block[1]
        if job.title not in old_headline:
            new_headline = f"意向岗位：{job.title} ｜ {old_headline}"
            header_block[1] = new_headline
            change_highlights.append(
                {
                    "section": "头部定位",
                    "before_hint": old_headline[:90],
                    "after_hint": new_headline[:90],
                    "reason": "前置目标岗位名称，帮助 HR 在 6 秒首屏扫读中快速识别岗位契合度。",
                }
            )
    elif len(header_block) == 1:
        new_headline = f"意向岗位：{job.title}"
        header_block.append(new_headline)
        change_highlights.append(
            {
                "section": "头部定位",
                "before_hint": "原简历无独立意向副标题",
                "after_hint": new_headline,
                "reason": "补充目标岗位定位行，明确投递意向。",
            }
        )
    reordered_lines.extend(header_block)

    # 2) 按章节内关键词命中数对连续 bullet 进行稳定重排（不增删任何事实）
    idx = first_sec_idx
    current_section_name = "综合内容"
    reordered_section_count = 0

    def _hit_score(text: str) -> int:
        low = text.lower()
        return sum(1 for kw in matched_keywords if kw.lower() in low)

    while idx < len(lines):
        line = lines[idx]
        stripped = line.strip()
        if not stripped:
            reordered_lines.append("")
            idx += 1
            continue
        m_sec = sec_re.match(stripped)
        if m_sec:
            current_section_name = m_sec.group(1).strip()
            reordered_lines.append(line)
            idx += 1
            continue
        if bullet_re.match(stripped):
            bullet_group: list[str] = []
            while idx < len(lines) and bullet_re.match(lines[idx].strip()):
                bullet_group.append(lines[idx])
                idx += 1
            if len(bullet_group) >= 2 and matched_keywords:
                scored = [
                    (_hit_score(b), -pos, b) for pos, b in enumerate(bullet_group)
                ]
                scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
                sorted_group = [item[2] for item in scored]
                if sorted_group != bullet_group:
                    reordered_section_count += 1
                    change_highlights.append(
                        {
                            "section": current_section_name,
                            "before_hint": bullet_group[0].strip()[:90],
                            "after_hint": sorted_group[0].strip()[:90],
                            "reason": f"按与「{job.title}」JD 关键词命中数重排顺序，优先露出最相关的真实经历。",
                        }
                    )
                reordered_lines.extend(sorted_group)
            else:
                reordered_lines.extend(bullet_group)
            continue
        reordered_lines.append(line)
        idx += 1

    if not change_highlights:
        change_highlights.append(
            {
                "section": "整体结构",
                "before_hint": "已保留原简历全部真实条目",
                "after_hint": f"已建立面向「{company_name} · {job.title}」的独立初稿版本",
                "reason": "当前段落顺序已较贴合目标岗位，可在编辑器中人工微调措辞，或复制 Agent 指令做深度精改。",
            }
        )

    tailored_text = "\n".join(reordered_lines).strip()
    truthfulness_checklist = [
        "本初稿由纯本地规则生成，100% 保留原简历真实经历与数字，未新增任何虚构信息。",
        f"共重排 {reordered_section_count} 个要点分组，命中 JD 真实关键词 {len(matched_keywords)} 个。",
        "建议重点核对下方「JD 缺口」，在面试前准备真实可讲的替代案例，切勿强行写入未做过的经历。",
    ]

    return {
        "version_name": f"{company_name} · {job.title}（本地对齐初稿）"[:180],
        "target_role": job.title[:160],
        "target_company": company_name[:160],
        "tailored_text": tailored_text,
        "change_highlights": change_highlights,
        "matched_keywords": matched_keywords,
        "unmatched_gaps": unmatched_gaps[:12],
        "truthfulness_checklist": truthfulness_checklist,
    }


def build_default_greeting_message(
    job: Job,
    rv: Any | None = None,
    company_intel: Any | None = None,
) -> str:
    """生成可直接审阅发送的定制 BOSS 打招呼话术（严禁编造经历，优先复用背调破冰话术）。"""
    if company_intel is not None:
        scripts = _safe_json_loads(getattr(company_intel, "icebreaker_scripts_json", "[]"), [])
        if isinstance(scripts, list):
            for s in scripts:
                clean = str(s or "").strip()
                if len(clean) >= 20:
                    return clean[:300]

    company_name = job.company.name if job.company else "贵司"
    matched_kws: list[str] = []
    if rv is not None:
        raw_kws = _safe_json_loads(getattr(rv, "matched_keywords_json", "[]"), [])
        if isinstance(raw_kws, list):
            matched_kws = [str(k).strip() for k in raw_kws if str(k).strip()][:4]

    kw_phrase = (
        f"岗位提到的「{'、'.join(matched_kws)}」与我的实际经历高度契合"
        if matched_kws
        else "我的过往经历与岗位要求比较契合"
    )
    return (
        f"您好！看到{company_name}正在招聘「{job.title}」，{kw_phrase}。"
        "我已根据该岗位整理好一版针对性简历（可随时发您审阅），"
        "期待有机会和您进一步沟通，也想简单了解下岗位目前的核心业务侧重，谢谢！"
    )
