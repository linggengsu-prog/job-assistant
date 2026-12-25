from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    Job,
    JobAnalysis,
    JobPersonaState,
)


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


# 基于真实岗位能力迁移关系的相近岗位族图谱
_ADJACENCY_CATALOG: list[dict[str, Any]] = [
    {
        "family_name": "AI 解决方案 / 售前顾问",
        "category_tag": "技术转译 × 客户方案",
        "trigger_terms": ["售前", "解决方案", "方案", "参数", "ai", "大模型", "agent", "知识库", "演示"],
        "keywords": ["AI解决方案", "售前方案", "大模型售前", "售前工程师", "行业解决方案"],
        "match_terms": ["售前", "解决方案", "方案", "大模型"],
        "reason": "你具备「技术参数转译 + 客户方案讲解 + AI 知识库落地」复合经历，切入 AI 售前/解决方案岗溢价空间最高。",
    },
    {
        "family_name": "AI 应用运营 / 智能体产品运营",
        "category_tag": "AI 落地 × 运营闭环",
        "trigger_terms": ["ai", "agent", "知识库", "话术", "运营", "复盘", "流程", "工作台", "提示词"],
        "keywords": ["AI产品运营", "AI运营", "大模型应用运营", "智能体运营", "知识库运营"],
        "match_terms": ["ai运营", "智能体", "大模型", "提示词", "产品运营"],
        "reason": "你已在内部跑通装备知识库与标准话术工作台，并能把上报回收率从 10% 提到 95%，天然契合 AI 应用落地运营。",
    },
    {
        "family_name": "B端产品运营 / 销售赋能运营",
        "category_tag": "资料体系 × 销售赋能",
        "trigger_terms": ["销售", "手册", "推广", "赋能", "复盘", "b端", "模板", "口径", "运营"],
        "keywords": ["B端产品运营", "销售运营", "销售赋能", "产品市场", "PMM"],
        "match_terms": ["产品运营", "销售运营", "b端", "项目运营", "pmm"],
        "reason": "主笔公司级销售推广手册并统一讲解口径，本质上就是 B 端产品市场（PMM）/ 销售赋能核心工作。",
    },
    {
        "family_name": "项目交付 / 实施项目运营",
        "category_tag": "跨部门推进 × 现场协同",
        "trigger_terms": ["项目", "台账", "推进", "现场", "展会", "演示", "协调", "闭环", "交付"],
        "keywords": ["项目运营", "项目实施", "交付运营", "项目助理", "客户实施"],
        "match_terms": ["项目运营", "项目实施", "交付", "项目管理", "项目经理"],
        "reason": "有装备台账全流程追溯、现场排障与展会执行经验，可平滑迁移至 B 端软件/硬件项目的交付与运营岗位。",
    },
    {
        "family_name": "客户成功经理 (CSM) / 技术支持顾问",
        "category_tag": "客户答疑 × 留存增长",
        "trigger_terms": ["客户", "答疑", "培训", "排障", "演示", "维保", "话术", "巡展"],
        "keywords": ["客户成功", "客户成功经理", "售前支持", "解决方案顾问", "实施顾问"],
        "match_terms": ["客户成功", "实施顾问", "技术支持", "售后", "售前支持"],
        "reason": "能把复杂技术讲清楚、独立完成客户现场演示与问题响应，适合 SaaS/AI 企业的客户成功或实施顾问方向。",
    },
    {
        "family_name": "内容营销 / B端增长策划",
        "category_tag": "新媒体 × 商业表达",
        "trigger_terms": ["新媒体", "视频", "剪辑", "采访", "直播", "话术", "辩论", "推广", "策划"],
        "keywords": ["B端内容运营", "品牌策划", "解决方案策划", "增长运营", "内容营销"],
        "match_terms": ["内容运营", "品牌策划", "推广", "策划", "营销"],
        "reason": "结合网络与新媒体专业背景、30+ 短视频与直播卖点转化经历，可承接 B 端硬科技企业的产品传播与内容策划。",
    },
    {
        "family_name": "硬件产品助理 / 行业研究助理",
        "category_tag": "竞品分析 × 参数梳理",
        "trigger_terms": ["竞品", "装备", "参数", "手册", "产品", "报告", "分析", "行业"],
        "keywords": ["产品助理", "硬件产品经理", "行业分析助理", "产品专员", "解决方案专员"],
        "match_terms": ["产品助理", "产品专员", "产品经理", "行业分析"],
        "reason": "你做过 5 类应急装备的参数解读、竞品对比和月度分析报告，具备硬件/科技产品助理的基本功。",
    },
]


def _compute_real_salary_band(matching_jobs: list[Job]) -> str:
    mins: list[int] = []
    maxs: list[int] = []
    for j in matching_jobs:
        if j.salary_min and j.salary_min > 0:
            mins.append(int(j.salary_min))
        if j.salary_max and j.salary_max > 0:
            maxs.append(int(j.salary_max))
    if not mins and not maxs:
        return "待搜岗验证"
    low = round(min(mins) / 1000.0, 1) if mins else round(min(maxs) / 1000.0, 1)
    high = round(max(maxs) / 1000.0, 1) if maxs else round(max(mins) / 1000.0, 1)
    low_s = str(int(low)) if low.is_integer() else str(low)
    high_s = str(int(high)) if high.is_integer() else str(high)
    return f"{low_s}–{high_s}K（本库 {len(matching_jobs)} 个样本）"


def _normalize_kw(kw: str) -> str:
    return re.sub(r"\s+", "", kw or "").lower()


def discover_similar_job_families(
    db: Session, persona: CapabilityPersona | None
) -> dict[str, Any]:
    """基于激活画像真实优势与本库高分/收藏/绿灯岗位，动态发现可迁移相近岗位族。"""
    app_settings = db.get(AppSettings, 1)
    existing_auto_kws = (
        _safe_json(app_settings.auto_collect_keywords_json, []) if app_settings else []
    )
    existing_persona_kws = (
        _safe_json(persona.recommended_keywords_json, []) if persona else []
    )
    existing_norm_set = {
        _normalize_kw(k) for k in [*existing_persona_kws, *existing_auto_kws] if k
    }

    # 构建当前画像证据文本
    persona_text_parts: list[str] = []
    if persona:
        persona_text_parts.append(persona.name or "")
        persona_text_parts.append(persona.positioning_summary or "")
        for s in _safe_json(persona.core_strengths_json, []):
            if isinstance(s, dict):
                persona_text_parts.append(str(s.get("skill", "")))
                persona_text_parts.append(str(s.get("evidence", "")))
        for fam in _safe_json(persona.target_job_families_json, []):
            if isinstance(fam, dict):
                persona_text_parts.append(str(fam.get("family_name", "")))
                persona_text_parts.extend(str(k) for k in fam.get("search_keywords", []))
    persona_blob = " ".join(persona_text_parts).lower()

    # 拉取本地真实岗位及当前画像状态/分析/公司背调
    jobs = (
        db.execute(
            select(Job).options(joinedload(Job.company).joinedload(Company.intel))
        )
        .unique()
        .scalars()
        .all()
    )
    state_map: dict[int, JobPersonaState] = {}
    if persona:
        for st in db.execute(
            select(JobPersonaState).where(JobPersonaState.persona_id == persona.id)
        ).scalars():
            state_map[st.job_id] = st

    latest_analysis_map: dict[int, JobAnalysis] = {}
    analysis_query = select(JobAnalysis).order_by(JobAnalysis.created_at.asc())
    if persona:
        analysis_query = analysis_query.where(JobAnalysis.persona_id == persona.id)
    for a in db.execute(analysis_query).scalars():
        latest_analysis_map[a.job_id] = a

    # 识别高价值种子岗位（已收藏 或 评分>=75 或 绿灯安全公司）
    seed_jobs: list[tuple[Job, float | None, bool, bool]] = []
    for j in jobs:
        st = state_map.get(j.id)
        if st and st.screen_status == "filtered":
            continue
        an = latest_analysis_map.get(j.id)
        score = float(an.total_score) if an else None
        is_fav = bool(st and st.action_status == "favorite")
        is_green = bool(
            j.company and j.company.intel and j.company.intel.verdict_light == "green"
        )
        if is_fav or is_green or (score is not None and score >= 75.0):
            seed_jobs.append((j, score, is_fav, is_green))

    seed_jobs.sort(key=lambda x: (1 if x[2] else 0, x[1] or 0.0), reverse=True)
    seed_titles_blob = " ".join(j.title for j, _, _, _ in seed_jobs).lower()

    results: list[dict[str, Any]] = []
    for entry in _ADJACENCY_CATALOG:
        # 1) 评估与当前画像优势及种子高分岗的契合度
        persona_hits = [t for t in entry["trigger_terms"] if t in persona_blob]
        seed_hits_jobs: list[str] = []
        for j, score, is_fav, _ in seed_jobs:
            title_low = j.title.lower()
            if any(mt in title_low for mt in entry["match_terms"]):
                tag = "已收藏" if is_fav else (f"{score:.0f}分" if score is not None else "绿灯")
                comp = j.company.name if j.company else ""
                seed_hits_jobs.append(f"{j.title}@{comp}({tag})" if comp else f"{j.title}({tag})")

        seed_term_bonus = sum(1 for t in entry["match_terms"] if t in seed_titles_blob)
        raw_relevance = len(persona_hits) * 9 + len(seed_hits_jobs) * 14 + seed_term_bonus * 6
        if raw_relevance <= 0 and persona is not None:
            continue

        # 2) 本库同类真实岗位样本统计（绝不编造薪资）
        sample_jobs = [
            j
            for j in jobs
            if any(mt in j.title.lower() for mt in entry["match_terms"])
            and (not state_map.get(j.id) or state_map[j.id].screen_status != "filtered")
        ]
        salary_band = _compute_real_salary_band(sample_jobs)

        basis_parts: list[str] = []
        if seed_hits_jobs:
            basis_parts.append("命中高价值岗位：" + "、".join(seed_hits_jobs[:2]))
        if persona_hits:
            basis_parts.append("匹配画像能力词：" + "、".join(persona_hits[:4]))
        source_basis = " ｜ ".join(basis_parts) if basis_parts else "基于通用岗位迁移关系推荐"

        kw_items = [
            {"keyword": kw, "is_new": _normalize_kw(kw) not in existing_norm_set}
            for kw in entry["keywords"]
        ]
        new_kw_count = sum(1 for item in kw_items if item["is_new"])
        match_hint = min(96, max(58, 52 + raw_relevance // 2))

        results.append(
            {
                "family_name": entry["family_name"],
                "category_tag": entry["category_tag"],
                "match_score_hint": match_hint,
                "source_basis": source_basis,
                "reason": entry["reason"],
                "expected_salary_band": salary_band,
                "existing_sample_count": len(sample_jobs),
                "new_keywords_count": new_kw_count,
                "suggested_keywords": kw_items,
            }
        )

    results.sort(
        key=lambda x: (x["match_score_hint"], x["new_keywords_count"]), reverse=True
    )
    top_families = results[:6]

    top_seed_summary = [
        f"{j.title}（{j.company.name if j.company else '未知'}，{score:.1f}分）"
        if score is not None
        else f"{j.title}（{j.company.name if j.company else '未知'}）"
        for j, score, _, _ in seed_jobs[:5]
    ]
    agent_prompt = (
        f"请结合我当前激活画像「{persona.name if persona else '默认画像'}」以及本库已验证的高分/绿灯岗位："
        f"{'、'.join(top_seed_summary) or '暂无高分样本'}，"
        "帮我再深挖 3–5 个平时容易忽略但高薪、少纯销售、能发挥我「技术转译 + 流程闭环 + AI 落地」优势的相近岗位族。"
        "每个方向请给出：岗位名称、为什么我能迁移过去、BOSS 搜索同义词（3–5 个）、以及筛选避坑提醒；"
        "严禁编造薪资或虚构招聘数据。"
    )

    return {
        "persona_id": persona.id if persona else None,
        "persona_name": persona.name if persona else "尚未激活画像",
        "seed_job_count": len(seed_jobs),
        "seed_job_highlights": top_seed_summary,
        "existing_keywords_count": len(existing_norm_set),
        "families": top_families,
        "agent_prompt": agent_prompt,
    }
