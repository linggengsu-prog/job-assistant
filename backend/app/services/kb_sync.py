from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import AppSettings, Company, Job, JobAnalysis
from app.services.screening import ensure_persona_states, get_active_persona

KB_ROOT = Path.home() / ".gemini" / "config" / "plugins" / "knowledge-organizer" / "kb"

VALID_CATEGORIES = (
    "01-AI与Agent开发",
    "02-考公考研与学术论文",
    "03-求职面试与职场成长",
    "04-办公剪辑与电脑数码",
    "05-摄影拍照与修图",
    "06-行业新闻与认知商业",
    "07-健身健康与生活技能",
    "08-游戏与兴趣专题",
    "09-待分类收件箱",
)

_CAT_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "01-AI与Agent开发",
        (
            "AI",
            "ai",
            "大模型",
            "LLM",
            "Agent",
            "智能体",
            "RAG",
            "Prompt",
            "提示词",
            "GPU",
            "芯片",
            "算力",
            "推理",
            "模型部署",
            "私有化部署",
            "Python",
            "Dify",
            "Coze",
            "MCP",
            "LangGraph",
            "LangChain",
        ),
    ),
    (
        "04-办公剪辑与电脑数码",
        (
            "原型",
            "Axure",
            "Figma",
            "SQL",
            "Excel",
            "PPT",
            "Word",
            "数据分析",
            "Linux",
            "Docker",
            "服务器",
            "硬件选型",
            "散热",
            "装机",
            "工作站",
            "剪辑",
            "剪映",
            "PS",
        ),
    ),
    (
        "06-行业新闻与认知商业",
        (
            "跨境",
            "亚马逊",
            "Amazon",
            "ERP",
            "SaaS",
            "物流",
            "货代",
            "供应链",
            "政务",
            "招投标",
            "标书",
            "智慧医疗",
            "快消",
            "合规",
            "保健品",
            "IPO",
            "商业模式",
            "盈利模式",
            "行业认知",
            "行业常识",
            "电商",
        ),
    ),
]

_STUDY_METHOD_BY_CAT: dict[str, list[str]] = {
    "01-AI与Agent开发": [
        "**先建概念图谱（1 天）**：对照岗位关键词梳理核心概念边界（如 RAG 切块/召回/重排、私有化部署 vs API 调用、幻觉控制与数据安全），用自己的话画 1 张流程图。",
        "**复盘已有真实案例（1 天）**：把你已落地的「AI Agent 装备知识库」按 `痛点 → 文档清洗 → 检索链路 → 评测指标 → 踩坑边界` 写成 1 页技术转译案例。",
        "**最小实战补洞（2–3 天）**：针对该岗最常问的 1 个盲区（如 RAG 评测集或本地/API Demo），跑通 1 个可演示的 5 分钟小样例并截图归档。",
    ],
    "04-办公剪辑与电脑数码": [
        "**高频技能拆解（1–2 天）**：按岗位要求列出最核心工具（如 Axure/Figma 原型、SQL 常用查询、Excel 透视或硬件选型清单），只学面试高频 20% 核心用法。",
        "**仿写 1 份真实业务产物（2 天）**：围绕目标公司产品做 1 份微型练习（如 1 页 PRD/原型草图、指标看板或硬件参数对比表），拒绝纯看视频不动手。",
        "**整理可复用模板（0.5 天）**：把练习产物沉淀为「结构模板 + 避坑清单」，面试时直接展示思路。",
    ],
    "06-行业新闻与认知商业": [
        "**吃透商业模式与术语（1 天）**：精读目标公司官网与近半年新闻，弄清「谁付钱、为什么付钱、核心交付指标、头部竞品是谁」，整理 10 个行业高频术语。",
        "**做 1 页竞品/场景简报（1–2 天）**：挑该司 1 个核心产品或典型客户场景，按 `客户痛点 → 产品卖点 → 落地障碍 → ROI 亮点` 写 1 页分析。",
        "**结合背景找迁移点（0.5 天）**：把你原有「智能硬件方案手册 + 流程闭环」翻译成该行业听得懂的语言。",
    ],
    "03-求职面试与职场成长": [
        "**打磨 3 个 STAR 证据故事（1 天）**：围绕岗位核心职责，精选你真实的 `0→1 手册`、`回收率 10%→95%`、`AI Agent 知识库` 三个案例，量化背景/动作/结果。",
        "**逐条模拟面试追问（1 天）**：对着下方「面试自检与 HR 核实清单」做录音/文字口述演练，把每道题回答控制在 60–90 秒内。",
        "**备好反问排雷清单（0.5 天）**：沟通前先确认双休、五险一金、真实日常工作占比与试用期考核标准，守住底线再做决定。",
    ],
}

_CAT_TOPIC_LABEL: dict[str, str] = {
    "01-AI与Agent开发": "AI与技术能力补齐",
    "04-办公剪辑与电脑数码": "工具与工程实操补齐",
    "06-行业新闻与认知商业": "行业认知与商业拆解",
    "03-求职面试与职场成长": "面试实战与核实备战",
}


def classify_gap_category(text: str) -> str:
    """按能力缺口关键词分类到知识整理插件 9 大目录之一。"""
    src = text or ""
    for cat, keywords in _CAT_RULES:
        if any(kw in src for kw in keywords):
            return cat
    return "03-求职面试与职场成长"


def _safe_obj(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _sanitize_slug(text: str, max_len: int = 24) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s·•｜|()（）\[\]【】,，。；：、]+', "", text or "")
    cleaned = cleaned.strip("_.-")
    return (cleaned[:max_len] or "岗位能力补齐")


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _pick_best_analyzed_job(db: Session, job_id: int | None = None) -> tuple[Job | None, JobAnalysis | None]:
    active_persona = get_active_persona(db)
    active_pid = active_persona.id if active_persona is not None else None

    if job_id is not None:
        job = (
            db.execute(
                select(Job)
                .options(
                    joinedload(Job.company).joinedload(Company.intel),
                    joinedload(Job.analyses),
                )
                .where(Job.id == job_id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if job is None:
            return None, None
        scoped = (
            [a for a in job.analyses if a.persona_id == active_pid]
            if active_pid is not None
            else list(job.analyses)
        )
        latest = max(scoped, key=lambda x: x.created_at) if scoped else None
        return job, latest

    # 自动选取：优先今日推荐中已分析的最佳绿灯岗位，否则从精选池选最佳绿灯岗位
    cfg = db.get(AppSettings, 1)
    daily_ids: list[int] = []
    if cfg is not None:
        raw_ids = _safe_obj(cfg.daily_recommend_job_ids_json, [])
        if isinstance(raw_ids, list):
            daily_ids = [int(x) for x in raw_ids if str(x).isdigit()]

    def _select_best_from_jobs(rows: list[Job]) -> tuple[Job | None, JobAnalysis | None]:
        candidates: list[tuple[tuple[int, float], Job, JobAnalysis]] = []
        state_map = (
            ensure_persona_states(db, active_persona, jobs=rows)
            if active_persona is not None
            else {}
        )
        for j in rows:
            pst = state_map.get(j.id)
            sc = (pst.screen_status if pst is not None else j.screen_status) or "qualified"
            if sc not in ("qualified", "manual_rescued"):
                continue
            scoped = (
                [a for a in j.analyses if a.persona_id == active_pid]
                if active_pid is not None
                else list(j.analyses)
            )
            if not scoped:
                continue
            latest = max(scoped, key=lambda x: x.created_at)
            v_light = j.company.intel.verdict_light if (j.company and j.company.intel) else ""
            key = (1 if v_light == "green" else 0, float(latest.total_score))
            candidates.append((key, j, latest))
        if not candidates:
            return None, None
        candidates.sort(key=lambda t: t[0], reverse=True)
        return candidates[0][1], candidates[0][2]

    if daily_ids:
        daily_rows = (
            db.execute(
                select(Job)
                .options(
                    joinedload(Job.company).joinedload(Company.intel),
                    joinedload(Job.analyses),
                )
                .where(Job.id.in_(daily_ids))
            )
            .unique()
            .scalars()
            .all()
        )
        best_j, best_a = _select_best_from_jobs(daily_rows)
        if best_j is not None:
            return best_j, best_a

    all_rows = (
        db.execute(
            select(Job)
            .options(
                joinedload(Job.company).joinedload(Company.intel),
                joinedload(Job.analyses),
            )
        )
        .unique()
        .scalars()
        .all()
    )
    return _select_best_from_jobs(all_rows)


def build_learning_cards_for_job(
    job: Job, analysis: JobAnalysis
) -> list[dict[str, Any]]:
    """根据岗位五维评估与入职对照矩阵，按知识整理 9 大分类生成学习卡片内容。"""
    today = _today_str()
    comp_name = job.company.name if job.company else "未知公司"
    intel = job.company.intel if job.company else None
    wc = _safe_obj(analysis.work_content_json, {})
    is_full_jd = wc.get("jd_source") == "full_jd" or bool(
        job.jd_text and len(job.jd_text.strip()) >= 30
    )
    matrix = _safe_obj(analysis.requirements_matrix_json, [])
    weaknesses = _safe_obj(analysis.weaknesses_json, [])
    interview_qs = _safe_obj(analysis.interview_questions_json, [])
    hr_qs = _safe_obj(intel.hr_verify_questions_json, []) if intel else []
    risks = _safe_obj(analysis.risks_json, [])

    grouped_gaps: dict[str, list[dict[str, str]]] = {}

    # 1. 入职对照矩阵中的 gap 与 partial
    if isinstance(matrix, list):
        for item in matrix:
            if not isinstance(item, dict):
                continue
            if item.get("status") not in ("gap", "partial"):
                continue
            req = str(item.get("requirement") or "").strip()
            ev = str(item.get("my_evidence") or "").strip()
            adv = str(item.get("advice") or "").strip()
            if not req:
                continue
            cat = classify_gap_category(f"{req} {adv}")
            grouped_gaps.setdefault(cat, []).append(
                {
                    "status": "缺口" if item.get("status") == "gap" else "部分满足",
                    "item": req,
                    "evidence": ev,
                    "advice": adv,
                }
            )

    # 2. 补充 weaknesses 中未重复覆盖的项
    for w in weaknesses if isinstance(weaknesses, list) else []:
        w_str = str(w).strip()
        if not w_str:
            continue
        cat = classify_gap_category(w_str)
        existing_texts = " ".join(x["item"] for x in grouped_gaps.get(cat, []))
        if w_str[:10] not in existing_texts:
            grouped_gaps.setdefault(cat, []).append(
                {
                    "status": "待强化",
                    "item": w_str,
                    "evidence": "来自五维评估短板分析",
                    "advice": "结合目标岗位高频场景做 1 份可展示的微型练习",
                }
            )

    # 3. 始终确保包含 03-求职面试与职场成长 备战卡
    grouped_gaps.setdefault("03-求职面试与职场成长", [])

    cards: list[dict[str, Any]] = []
    comp_slug = _sanitize_slug(comp_name, 10)
    role_slug = _sanitize_slug(job.title, 12)
    source_url = job.source_url or "https://www.zhipin.com"

    for cat in sorted(grouped_gaps.keys()):
        items = grouped_gaps[cat]
        topic = _CAT_TOPIC_LABEL.get(cat, "能力补齐与学习方法")
        title = f"{comp_name}·{topic}"
        filename = f"{today}_{comp_slug}_{role_slug}_{_sanitize_slug(topic, 10)}.md"
        methods = _STUDY_METHOD_BY_CAT.get(cat, _STUDY_METHOD_BY_CAT["03-求职面试与职场成长"])
        confidence = (
            "基于完整 JD 与真实公司背调生成（可信度高）"
            if is_full_jd
            else "基于岗位摘要与公开背调生成（待补齐完整 JD 交叉核验）"
        )
        tags = ["求职联动", comp_name, topic]
        if cat == "01-AI与Agent开发":
            tags.extend(["AI应用", "能力补齐"])
        elif cat == "04-办公剪辑与电脑数码":
            tags.extend(["效率工具", "技能补齐"])
        elif cat == "06-行业新闻与认知商业":
            tags.extend(["行业研究", "商业模式"])
        else:
            tags.extend(["面试", "STAR表达"])
        tags_yaml = json.dumps(list(dict.fromkeys(tags)), ensure_ascii=False)

        gap_lines: list[str] = []
        if items:
            for idx, it in enumerate(items, start=1):
                line = f"{idx}. **[{it['status']}] {it['item']}**"
                if it.get("evidence"):
                    line += f"\n   - 现状对照：{it['evidence']}"
                if it.get("advice"):
                    line += f"\n   - 针对建议：{it['advice']}"
                gap_lines.append(line)
        else:
            gap_lines.append(
                "1. **[面试备战] 围绕该岗核心卖点串联证据链**：重点把真实经历翻译成对方业务听得懂的结果语言。"
            )

        method_lines = [f"{idx}. {m}" for idx, m in enumerate(methods, start=1)]

        extra_section_lines: list[str] = []
        if cat == "03-求职面试与职场成长":
            if interview_qs:
                extra_section_lines.append("\n### 模拟面试高频追问")
                for q in interview_qs[:4]:
                    extra_section_lines.append(f"- {q}")
            if hr_qs:
                extra_section_lines.append("\n### 必问 HR 核实排雷清单")
                for q in hr_qs[:4]:
                    extra_section_lines.append(f"- {q}")

        boundary_lines = [
            f"- 目标岗位：**{job.title} @ {comp_name}**（{job.salary_raw or '面议'} · 综合分 **{analysis.total_score:.1f}** · {analysis.recommend_level}）。",
            (
                "- 信息来源为完整 JD，可直接按清单定向准备。"
                if is_full_jd
                else "- **当前岗位尚未补齐完整 JD**，部分技能缺口属于同类型岗位高概率推断；建议在求职工作台补全完整 JD 后复核本卡。"
            ),
        ]
        if risks:
            boundary_lines.append(f"- 风险提示：{risks[0]}")

        body = "\n".join(
            [
                "---",
                f'title: "{title}"',
                f'date: "{today}"',
                f'category: "{cat}"',
                'source_type: "AI求职工作台推荐联动"',
                'source_author: "JOB ASSISTANT · 每日推荐引擎"',
                f'source_url: "{source_url}"',
                'chain_stage: "实战方法 / 评测复盘/行动"',
                f"tags: {tags_yaml}",
                f'confidence: "{confidence}"',
                "---",
                "",
                f"# {title}",
                "",
                "## 一句话核心结论",
                f"> 冲刺 **{comp_name} · {job.title}**（评分 **{analysis.total_score:.1f}**），本分类需优先补齐 **{len(items) if items else 1} 项能力/备战动作**，按下方 3 步最小闭环推进即可高效转化为面试加分项。",
                "",
                "## 精华要点拆解",
                "",
                "### 待补齐能力清单",
                *gap_lines,
                "",
                "### 推荐学习方法（可执行 3 步）",
                *method_lines,
                *extra_section_lines,
                "",
                "## 边界条件 / 反例 / 注意事项",
                *boundary_lines,
                "",
                "## 关联节点与待补齐问题",
                f"- **来源岗位档案**：JOB ASSISTANT `#{job.id}`（{comp_name} · {job.title}）",
                "- **待验证或继续追问的问题**：完成上述练习后，复盘能否用 60 秒讲清「我如何用最小成本补齐这个短板并产出真实结果」。",
                "",
            ]
        )

        cards.append(
            {
                "category": cat,
                "title": title,
                "filename": filename,
                "date": today,
                "confidence": "摘要推断待核验" if not is_full_jd else "基于完整 JD",
                "chain_stage": "实战方法 / 评测复盘/行动",
                "content": body,
            }
        )

    return cards


def refresh_kb_index(new_entries: list[dict[str, Any]]) -> None:
    """安全更新 kb/INDEX.md：重算 9 大分类真实计数，并幂等追加新卡片行（绝不破坏既有记录）。"""
    index_path = KB_ROOT / "INDEX.md"
    if not index_path.is_file():
        return
    text = index_path.read_text(encoding="utf-8")

    # 1. 更新分类总览看板真实计数
    for cat in VALID_CATEGORIES:
        cat_dir = KB_ROOT / cat
        cards_cnt = (
            len(list((cat_dir / "cards").glob("*.md")))
            if (cat_dir / "cards").is_dir()
            else 0
        )
        chains_cnt = (
            len(list((cat_dir / "chains").glob("*.md")))
            if (cat_dir / "chains").is_dir()
            else 0
        )
        if cards_cnt > 0:
            status_str = "🟢 已启动（含示范闭环链）" if chains_cnt > 0 else "🟢 已启动"
        else:
            status_str = "⚪ 待入库"

        pattern = re.compile(
            rf"^(\|\s*\d+\s*\|\s*\[{re.escape(cat)}\]\(\./{re.escape(cat)}/README\.md\)\s*\|\s*)(\d+)(\s*\|\s*)(\d+)(\s*\|\s*)([^|]+?)(\s*\|.*)$",
            re.MULTILINE,
        )

        def _repl(m: re.Match[str], cc: int = cards_cnt, ch: int = chains_cnt, st: str = status_str) -> str:
            return f"{m.group(1)}{cc}{m.group(3)}{ch}{m.group(5)}{st}{m.group(7)}"

        text = pattern.sub(_repl, text)

    # 2. 在「## 二、已入库知识卡片」表格末尾按路径去重追加/更新
    lines = text.splitlines()
    sec2_idx = -1
    insert_idx = -1
    for i, line in enumerate(lines):
        if line.strip().startswith("## 二、已入库知识卡片"):
            sec2_idx = i
            continue
        if sec2_idx >= 0 and i > sec2_idx:
            if line.strip().startswith("|"):
                insert_idx = i + 1
            elif line.strip().startswith("---") or line.strip().startswith("## "):
                break

    if insert_idx != -1:
        for entry in new_entries:
            rel_link = f"./{entry['category']}/cards/{entry['filename']}"
            row_str = (
                f"| {entry['date']} | {entry['category']} | "
                f"[{entry['title']}]({rel_link}) | {entry['chain_stage']} | {entry['confidence']} |"
            )
            replaced = False
            for j in range(sec2_idx, min(insert_idx, len(lines))):
                if rel_link in lines[j]:
                    lines[j] = row_str
                    replaced = True
                    break
            if not replaced:
                lines.insert(insert_idx, row_str)
                insert_idx += 1

    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sync_job_gaps_to_kb(db: Session, job_id: int | None = None) -> dict[str, Any]:
    """将指定（或当日最佳推荐）岗位的待补齐能力与学习方法按分类同步进知识整理插件。"""
    if not KB_ROOT.is_dir():
        return {
            "synced": False,
            "reason": "kb_not_found",
            "message": f"未检测到知识整理插件目录：{KB_ROOT}",
            "cards_written": [],
        }

    job, analysis = _pick_best_analyzed_job(db, job_id=job_id)
    if job is None:
        return {
            "synced": False,
            "reason": "no_job",
            "message": "当前暂无可同步的精选已分析岗位，请先完成推荐拉取与评估。",
            "cards_written": [],
        }
    if analysis is None:
        return {
            "synced": False,
            "reason": "not_analyzed",
            "message": f"岗位「{job.title}」尚未生成五维评估与入职对照矩阵，请先完成深评后再同步到知识整理。",
            "cards_written": [],
        }

    cards = build_learning_cards_for_job(job, analysis)
    written: list[dict[str, Any]] = []
    for c in cards:
        cat_cards_dir = KB_ROOT / c["category"] / "cards"
        cat_cards_dir.mkdir(parents=True, exist_ok=True)
        out_path = cat_cards_dir / c["filename"]
        out_path.write_text(c["content"], encoding="utf-8")
        written.append(
            {
                "category": c["category"],
                "title": c["title"],
                "filename": c["filename"],
                "path": str(out_path),
                "date": c["date"],
                "chain_stage": c["chain_stage"],
                "confidence": c["confidence"],
            }
        )

    refresh_kb_index(written)

    comp_name = job.company.name if job.company else "未知公司"
    cat_list = "、".join(dict.fromkeys(w["category"] for w in written))
    summary = (
        f"已将「{comp_name} · {job.title}」的待补齐能力与学习方法同步至知识整理（新增/更新 {len(written)} 张卡，分类：{cat_list}）"
    )
    cfg = db.get(AppSettings, 1)
    if cfg is not None:
        cfg.daily_recommend_last_kb_sync_at = _now_str()
        cfg.daily_recommend_last_kb_sync_summary = summary
        db.commit()

    return {
        "synced": True,
        "job_id": job.id,
        "job_title": job.title,
        "company_name": comp_name,
        "total_score": round(float(analysis.total_score), 1),
        "cards_written": written,
        "kb_root": str(KB_ROOT),
        "message": summary,
    }
