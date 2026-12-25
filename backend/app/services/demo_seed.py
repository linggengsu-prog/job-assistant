from __future__ import annotations

import base64
import hashlib
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal
from app.models import (
    AppSettings,
    CapabilityPersona,
    Company,
    CompanyIntel,
    DeliveryRecord,
    Job,
    JobAnalysis,
    JobPersonaState,
    Resume,
    ResumeVersion,
    SearchTask,
    UserProfile,
)
from app.services.docx_inplace import extract_docx_slots
from app.services.resume_exporter import materialize_version_files

# 1x1 透明 PNG 占位符，用于验证原件 Word 嵌入式图片 100% 保留
_DEMO_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

_DEMO_RESUME_TEXT = """林明远
方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地
138-0000-2026 | lin.demo@example.com | 现居深圳 · 可接受短期出差

【核心优势】
- 从 0 到 1 搭建资料体系：5 个月主笔公司级销售推广手册，覆盖 5 类产品线，统一销售端讲解口径。
- 技术与业务之间的转译层：掌握主力产品操作、维保要点与常见故障判定，可独立完成客户演示与排障答疑。
- 数据闭环与 AI 应用落地：将推广计划回收率由 10% 提升至 95%；自主搭建内部知识库与话术工作台并投用。

【工作经历】
深圳明辰智能设备有限公司 ｜方案策划工程师（方案推广部 · 全职） 2025.06 – 至今
- 销售推广手册（0→1）：按「参数—场景—卖点」结构重构产品介绍逻辑，主笔 5 类产品参数解读与竞品对比。
- 推广数据复盘闭环：建立月度推广计划上报模板，统一字段与节点，回收率由 10% 提升至 95%，输出月度报告 6 份。
- 设备台账管理：负责 30 台（套）演示样机出入库登记与台账核对，做到账实一致、全流程可追溯。
- 客户方案与现场支撑：输出产品配置与宣讲方案，赴客户现场演示并参与行业展会 4 场。

【AI 应用实践】
内部产品知识库与标准话术工作台 ｜主责 · 自主发起 · 已内部投用
- 业务痛点：产品资料分散在多份文档中，新人上手依赖口头传授，客户答疑响应慢、口径易偏差。
- 落地方案：利用 AI Agent 工作流将全系规格参数、应用场景与维保要点结构化归档，固化标准话术并支持按场景检索。
- 落地成果：部门内部正式投用，销售讲解口径实现统一，新人可自主查阅，手册与客户方案共用单一信源。

【技能与工具】
- 产品与市场：推广手册编写、技术参数转译、卖点提炼、竞品对比、方案宣讲、展会执行
- 数据与工具：推广数据复盘、模板设计、Excel、PPT、Word、AI Agent 辅助工作流

【教育背景】
华南示范学院 ｜网络与新媒体（本科） 2021.09 – 2025.06
荣誉：创新创业大赛省级二等奖 ｜ 全国大学生广告艺术大赛入围奖 · 证书：CET-4"""


def _build_demo_docx_bytes() -> bytes:
    doc = Document()
    p_pic = doc.add_paragraph()
    p_pic.add_run().add_picture(io.BytesIO(_DEMO_TINY_PNG), width=Inches(0.55))

    p_name = doc.add_paragraph()
    rn = p_name.add_run("林明远")
    rn.bold = True
    rn.font.size = Pt(16)
    rn.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    p_sub = doc.add_paragraph()
    rs = p_sub.add_run("方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地")
    rs.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)

    doc.add_paragraph("138-0000-2026 | lin.demo@example.com | 现居深圳 · 可接受短期出差")
    doc.add_paragraph("【核心优势】")

    for lead, body in [
        ("从 0 到 1 搭建资料体系：", "5 个月主笔公司级销售推广手册，覆盖 5 类产品线，统一销售端讲解口径。"),
        ("技术与业务之间的转译层：", "掌握主力产品操作、维保要点与常见故障判定，可独立完成客户演示与排障答疑。"),
        ("数据闭环与 AI 应用落地：", "将推广计划回收率由 10% 提升至 95%；自主搭建内部知识库与话术工作台并投用。"),
    ]:
        p = doc.add_paragraph()
        r1 = p.add_run(lead)
        r1.bold = True
        r2 = p.add_run(body)
        r2.bold = False

    doc.add_paragraph("【工作经历】")
    doc.add_paragraph("深圳明辰智能设备有限公司 ｜方案策划工程师（方案推广部 · 全职） 2025.06 – 至今")
    p_b = doc.add_paragraph()
    r1 = p_b.add_run("销售推广手册（0→1）：")
    r1.bold = True
    p_b.add_run("按「参数—场景—卖点」结构重构产品介绍逻辑，主笔 5 类产品参数解读与竞品对比。")

    tbl = doc.add_table(rows=1, cols=2)
    tbl.cell(0, 0).paragraphs[0].text = "关键量化成果"
    tbl.cell(0, 1).paragraphs[0].text = "推广计划回收率 10% → 95% ｜ 月度报告 6 份 ｜ 行业展会 4 场"

    doc.add_paragraph("【教育背景】")
    doc.add_paragraph("华南示范学院 ｜网络与新媒体（本科） 2021.09 – 2025.06")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _hash(text: str) -> str:
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()


def seed_demo_database() -> dict[str, Any]:
    """幂等写入云端作品集全脱敏演示数据（仅在 DEMO_MODE=true 且库为空时执行）。"""
    settings.ensure_dirs()
    with SessionLocal() as db:
        existing_jobs = db.execute(select(func.count(Job.id))).scalar() or 0
        if existing_jobs > 0:
            return {"seeded": False, "reason": "already_populated", "jobs": existing_jobs}

        now = datetime.now(timezone.utc)

        # 1. 基础档案与演示设置
        profile = db.get(UserProfile, 1)
        if profile is not None:
            profile.education = "本科 / 网络与新媒体"
            profile.target_city = "深圳"
            profile.current_role = "方案策划工程师"
            profile.current_industry = "智能硬件与 AI 应用"
            profile.salary_min = 12000
            profile.salary_max = 20000
            profile.preferences = "优先双休和五险一金；重视 AI 应用落地与职业成长；拒绝纯电销与高频外派"

        app_settings = db.get(AppSettings, 1)
        if app_settings is not None:
            app_settings.ai_mode = "agent"
            app_settings.auto_collect_enabled = False
            app_settings.daily_recommend_enabled = True
            app_settings.daily_recommend_auto_sync_kb = False
            app_settings.daily_recommend_last_date = now.strftime("%Y-%m-%d")
            app_settings.daily_recommend_last_status = "在线演示沙盒：展示精选脱敏岗位与每日评估闭环"

        # 2. 虚拟通用简历 + 嵌入式图片 Word 原件
        demo_docx_bytes = _build_demo_docx_bytes()
        resume = Resume(
            name="林明远 · 方案策划与 AI 应用（演示原件）",
            file_name="林明远_通用简历_演示原件.docx",
            file_type="docx",
            raw_text=_DEMO_RESUME_TEXT,
            content_hash=_hash(_DEMO_RESUME_TEXT),
            is_primary=True,
        )
        db.add(resume)
        db.flush()

        docx_target = settings.resume_files_dir / f"resume_{resume.id}_demo_master.docx"
        docx_target.write_bytes(demo_docx_bytes)
        slots = extract_docx_slots(demo_docx_bytes)
        resume.original_file_path = docx_target.relative_to(settings.data_path).as_posix()
        resume.original_file_ext = "docx"
        resume.docx_slots_json = json.dumps(slots, ensure_ascii=False)

        # 3. 两套可切换画像（演示多简历/多画像工作空间隔离）
        persona1 = CapabilityPersona(
            resume_id=resume.id,
            name="AI 方案转译 × 流程闭环 × Agent 落地",
            positioning_summary="不局限于原行业职称，发挥「技术参数转译 + 客户方案演示 + 数据复盘闭环 + AI 知识库搭建」复合优势，主打 AI 解决方案售前、AI 产品运营与 B 端方案策划。",
            core_strengths_json=json.dumps(
                [
                    {"skill": "AI Agent 知识库落地", "evidence": "自主搭建内部产品知识库与标准话术工作台并投用"},
                    {"skill": "技术与业务转译", "evidence": "5 个月 0→1 主笔 5 类产品推广手册与客户方案"},
                    {"skill": "数据闭环与推进", "evidence": "推广计划回收率由 10% 提升至 95%，输出月度报告 6 份"},
                ],
                ensure_ascii=False,
            ),
            target_job_families_json=json.dumps(
                [
                    {"family_name": "AI 解决方案 / 售前顾问", "reason": "方案转译 + AI 知识库案例高度契合", "search_keywords": ["AI解决方案", "大模型售前", "售前工程师"]},
                    {"family_name": "AI 产品运营 / 智能体运营", "reason": "内部工作台投用经验直接可迁移", "search_keywords": ["AI产品运营", "智能体运营", "B端产品运营"]},
                ],
                ensure_ascii=False,
            ),
            avoid_red_flags_json=json.dumps(["纯电销", "单休", "驻场外派", "培训贷"], ensure_ascii=False),
            recommended_keywords_json=json.dumps(["AI解决方案", "售前方案", "AI产品运营", "项目运营", "B端产品运营"], ensure_ascii=False),
            target_city="深圳",
            salary_min=12000,
            salary_max=20000,
            experience_tier="entry",
            graduation_year="2025",
            major_category="media_biz",
            custom_red_flags_json=json.dumps(["电销", "外派"], ensure_ascii=False),
            persona_version=1,
            source_engine="agent",
            is_active=True,
        )
        persona2 = CapabilityPersona(
            resume_id=resume.id,
            name="B 端 SaaS 产品运营 × 增长复盘",
            positioning_summary="偏向内容沉淀、推广数据复盘与销售赋能运营，重点筛选双休且团队成熟的深圳 SaaS / 科技公司产品运营岗位。",
            core_strengths_json=json.dumps(
                [
                    {"skill": "销售赋能与手册体系", "evidence": "统一销售端讲解口径，降低新人上手成本"},
                    {"skill": "流程模板与数据驱动", "evidence": "建立标准化上报机制，回收率 10% → 95%"},
                ],
                ensure_ascii=False,
            ),
            target_job_families_json=json.dumps(
                [
                    {"family_name": "B端产品运营 / PMM", "reason": "参数转译与竞品对比基本功扎实", "search_keywords": ["产品运营", "销售运营", "PMM"]},
                ],
                ensure_ascii=False,
            ),
            avoid_red_flags_json=json.dumps(["纯销售", "驻场", "单休"], ensure_ascii=False),
            recommended_keywords_json=json.dumps(["产品运营", "销售运营", "内容运营", "用户运营"], ensure_ascii=False),
            target_city="深圳",
            salary_min=10000,
            salary_max=16000,
            experience_tier="junior",
            graduation_year="",
            major_category="media_biz",
            custom_red_flags_json=json.dumps(["地推"], ensure_ascii=False),
            persona_version=1,
            source_engine="agent",
            is_active=False,
        )
        db.add_all([persona1, persona2])
        db.flush()

        # 4. 12 个虚拟深圳演示岗位（8 精选 + 4 自动排雷）及公司三层背调
        demo_jobs_spec = [
            {
                "title": "AI 大模型解决方案售前工程师",
                "company": "星云智能科技",
                "industry": "人工智能",
                "scale": "100-499人",
                "stage": "B轮",
                "district": "南山区",
                "salary_raw": "15-24K",
                "smin": 15000,
                "smax": 24000,
                "edu": "本科",
                "exp": "1年以内",
                "welfare": ["双休", "五险一金", "补充医疗", "定期体检"],
                "hr_active": "刚刚活跃",
                "verdict": "green",
                "scores": (22.0, 23.0, 18.0, 13.0, 13.0),
                "total": 89.0,
                "level": "强烈推荐",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": True,
                "jd": "岗位职责：\n1. 面向 B 端行业客户梳理 AI 大模型及知识库场景需求，输出解决方案 PPT 与演示 Demo；\n2. 配合销售团队完成客户交流、价值讲解、POC 方案协调及标书资料沉淀；\n3. 将一线技术能力转译为业务语言，建立标准化行业话术与案例库。\n任职要求：\n1. 本科及以上学历，对大模型 / Agent / 企业知识库有真实搭建或使用经验；\n2. 具备良好的方案写作、结构化表达与跨部门推进能力；\n3. 有智能硬件、SaaS 或 B 端项目方案策划经验者优先。",
                "business_model": "企业级大模型知识库与智能客服 SaaS 订阅 + 私有化交付，主要服务制造、政务与连锁零售客户。",
                "work_env": "南山科技园甲级写字楼，早 9:30 晚 6:30 双休（季度版本发布前偶有加班）。",
                "icebreaker": "您好！看到星云智能在招 AI 大模型解决方案售前，我曾从 0 到 1 搭建过内部 AI Agent 知识库与话术工作台，也主笔过 5 类产品的客户方案手册，方便发您一份针对性简历深入沟通吗？",
                "matrix": [
                    {"requirement": "AI 大模型 / Agent / 知识库实践", "status": "met", "my_evidence": "自主发起并投用内部 AI Agent 知识库与话术工作台", "advice": "重点展示文档清洗结构化与检索效果"},
                    {"requirement": "B 端方案编写与表达转译", "status": "met", "my_evidence": "5 个月主笔 5 类产品推广手册与 4 场展会宣讲", "advice": "突出从参数到场景卖点的转译逻辑"},
                    {"requirement": "大模型底层微调或 GPU 部署", "status": "gap", "my_evidence": "偏应用落地与业务侧，无底层模型研发经历", "advice": "切勿写入简历，面试强调业务型售前价值"},
                ],
            },
            {
                "title": "AI 产品运营（智能体方向）",
                "company": "深澜数智",
                "industry": "企业服务",
                "scale": "100-499人",
                "stage": "A轮",
                "district": "南山区",
                "salary_raw": "14-20K",
                "smin": 14000,
                "smax": 20000,
                "edu": "本科",
                "exp": "经验不限",
                "welfare": ["双休", "五险一金", "下午茶", "年终奖"],
                "hr_active": "今日活跃",
                "verdict": "green",
                "scores": (20.0, 22.0, 18.0, 12.0, 13.0),
                "total": 85.0,
                "level": "强烈推荐",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": True,
                "jd": "岗位职责：\n1. 负责企业智能体平台的行业模板库建设、提示词优化与客户上手指南编写；\n2. 建立使用数据周报与月报复盘机制，推动客户留存与活跃度提升；\n3. 收集客户反馈，协同产品与研发迭代功能。\n任职要求：\n1. 本科及以上学历，熟悉 AI Agent 工作流，有知识库搭建经验优先；\n2. 数据敏感度高，具备文档沉淀与跨团队推动闭环能力。",
                "business_model": "低代码 AI 工作流平台按席位订阅，核心客群为跨境电商与中大型运营团队。",
                "work_env": "扁平化产研团队，双休不打卡，鼓励使用 AI 工具提效。",
                "icebreaker": "您好！我刚看到深澜数智的智能体产品运营岗，我既有内部知识库工作台搭建经验，也有把推广上报回收率从 10% 拉到 95% 的数据闭环案例，期待沟通。",
                "matrix": [
                    {"requirement": "AI 智能体模板与文档沉淀", "status": "met", "my_evidence": "独立搭建知识库与标准话术体系", "advice": "可附一页流程架构图"},
                    {"requirement": "运营数据周月报复盘", "status": "met", "my_evidence": "输出月度分析报告 6 份，回收率 10%→95%", "advice": "用 STAR 结构讲述指标提升路径"},
                ],
            },
            {
                "title": "B 端销售赋能与产品市场专员（PMM）",
                "company": "启航云软件",
                "industry": "计算机软件",
                "scale": "500-999人",
                "stage": "C轮",
                "district": "福田区",
                "salary_raw": "13-18K·14薪",
                "smin": 13000,
                "smax": 18000,
                "edu": "本科",
                "exp": "1-3年",
                "welfare": ["双休", "五险一金", "带薪年假", "交通补助"],
                "hr_active": "3日内活跃",
                "verdict": "green",
                "scores": (20.0, 20.0, 17.0, 14.0, 12.0),
                "total": 83.0,
                "level": "强烈推荐",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": False,
                "jd": "负责 B 端 SaaS 产品销售手册、竞品对比卡片、宣讲 PPT 与客户案例沉淀；配合区域销售做产品培训与展会物料统筹。",
                "business_model": "跨境 ERP 与财税 SaaS，现金流稳健，续费率较高。",
                "work_env": "福田核心商圈，规范管理，五险一金全额缴纳，双休。",
                "icebreaker": "您好！我做过 5 类产品线从 0 到 1 的销售推广手册和竞品对比，统一过团队讲解口径，与贵司销售赋能/PMM 方向非常贴合。",
                "matrix": [
                    {"requirement": "销售手册与竞品对比编写", "status": "met", "my_evidence": "主笔公司级销售手册，覆盖 5 类产品", "advice": "准备好脱敏样例目录"},
                    {"requirement": "SaaS 行业经验", "status": "partial", "my_evidence": "目前在智能硬件领域，但方法论高度通用", "advice": "强调已自学并能快速上手 B 端软件"},
                ],
            },
            {
                "title": "项目运营专员（政企数字化）",
                "company": "蓝图智慧互联",
                "industry": "物联网",
                "scale": "100-499人",
                "stage": "B轮",
                "district": "宝安区",
                "salary_raw": "12-16K",
                "smin": 12000,
                "smax": 16000,
                "edu": "本科",
                "exp": "1年以内",
                "welfare": ["五险一金", "双休", "餐补"],
                "hr_active": "本周活跃",
                "verdict": "yellow",
                "scores": (17.0, 18.0, 17.0, 11.0, 12.0),
                "total": 75.0,
                "level": "重点了解",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": False,
                "jd": "跟踪政企数字化交付项目节点与台账，协调现场演示、客户验收和月度复盘报告。",
                "business_model": "智慧园区与应急指挥物联网集成，按项目里程碑回款。",
                "work_env": "待面试核实项目高峰期出差频率与加班补贴。",
                "icebreaker": "您好，我有 30 套设备全流程台账管理及 4 场展会现场支撑经验，想了解该岗位目前的交付项目类型。",
                "matrix": [
                    {"requirement": "台账管理与节点跟踪", "status": "met", "my_evidence": "管理 30 台（套）样机全流程可追溯台账", "advice": "突出跨部门跟进闭环能力"},
                ],
            },
            {
                "title": "解决方案策划专员",
                "company": "极光智造装备",
                "industry": "智能制造",
                "scale": "500-999人",
                "stage": "已上市",
                "district": "龙华区",
                "salary_raw": "12-17K",
                "smin": 12000,
                "smax": 17000,
                "edu": "本科",
                "exp": "经验不限",
                "welfare": ["五险一金", "双休", "年终奖", "定期体检"],
                "hr_active": "刚刚活跃",
                "verdict": "yellow",
                "scores": (18.0, 17.0, 17.0, 13.0, 11.0),
                "total": 76.0,
                "level": "重点了解",
                "screen_p1": "qualified",
                "screen_p2": "filtered",
                "reasons_p1": [],
                "reasons_p2": ["偏硬件装备方案，与 B 端 SaaS 画像方向差异较大"],
                "fav_p1": False,
                "jd": "负责行业解决方案书、产品参数白皮书编写及重点客户交流演示。",
                "business_model": "工业自动化设备研发制造，B2B 直销 + 渠道。",
                "work_env": "龙华产业园，规范双休，需确认是否包含厂区值班。",
                "icebreaker": "您好！我当前正好负责智能硬件方案策划与推广手册体系，想进一步沟通贵司方案团队分工。",
                "matrix": [],
            },
            {
                "title": "B 端内容与增长运营",
                "company": "麦穗协同科技",
                "industry": "互联网",
                "scale": "20-99人",
                "stage": "天使轮",
                "district": "南山区",
                "salary_raw": "11-15K",
                "smin": 11000,
                "smax": 15000,
                "edu": "本科",
                "exp": "1年以内",
                "welfare": ["双休", "五险一金"],
                "hr_active": "今日活跃",
                "verdict": "yellow",
                "scores": (16.0, 18.0, 15.0, 9.0, 12.0),
                "total": 70.0,
                "level": "建议了解",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": False,
                "jd": "负责公众号/短视频产品案例策划、获客落地页文案与转化数据复盘。",
                "business_model": "早期 AI 协作工具，处于快速试错增长期。",
                "work_env": "小团队节奏较快，需重点核实业务现金流与社保基数。",
                "icebreaker": "您好，我本科网络与新媒体，有产品手册编写和 AI 工具落地经历，期待交流内容增长方向。",
                "matrix": [],
            },
            {
                "title": "客户成功经理（助理/初级）",
                "company": "锐析数据",
                "industry": "大数据",
                "scale": "100-499人",
                "stage": "B轮",
                "district": "福田区",
                "salary_raw": "12-16K",
                "smin": 12000,
                "smax": 16000,
                "edu": "本科",
                "exp": "1-3年",
                "welfare": ["双休", "五险一金", "定期体检"],
                "hr_active": "本周活跃",
                "verdict": "yellow",
                "scores": (17.0, 17.0, 15.0, 12.0, 11.0),
                "total": 72.0,
                "level": "建议了解",
                "screen_p1": "qualified",
                "screen_p2": "qualified",
                "reasons_p1": [],
                "reasons_p2": [],
                "fav_p1": False,
                "jd": "负责企业客户培训答疑、新版本功能宣讲及续费健康度跟进。",
                "business_model": "BI 数据分析平台年度订阅。",
                "work_env": "福田办公区，需核实是否背负续费销售指标。",
                "icebreaker": "您好！我具备现场客户答疑、产品培训手册编写和数据分析基础，想了解贵司 CSM 团队职责边界。",
                "matrix": [],
            },
            {
                "title": "企业知识库实施顾问",
                "company": "云帆企服",
                "industry": "企业服务",
                "scale": "100-499人",
                "stage": "A轮",
                "district": "南山区",
                "salary_raw": "13-18K",
                "smin": 13000,
                "smax": 18000,
                "edu": "本科",
                "exp": "经验不限",
                "welfare": ["双休", "五险一金", "加班补助"],
                "hr_active": "刚刚活跃",
                "verdict": "yellow",
                "scores": (19.0, 19.0, 17.0, 11.0, 11.0),
                "total": 77.0,
                "level": "重点了解",
                "screen_p1": "qualified",
                "screen_p2": "filtered",
                "reasons_p1": [],
                "reasons_p2": ["偏实施交付型岗位，与当前纯运营画像有偏移"],
                "fav_p1": False,
                "jd": "帮助客户梳理内部文档体系、搭建 RAG 企业知识库、编写操作规范并组织上线培训。",
                "business_model": "企业知识管理软件 + 定制化上线辅导。",
                "work_env": "需确认客户现场驻点占比与差旅标准。",
                "icebreaker": "您好！我亲手从 0 到 1 搭建过公司内部产品知识库并投入日常使用，非常契合贵司实施顾问方向。",
                "matrix": [],
            },
            # 4 个自动排雷噪音岗
            {
                "title": "高薪商务拓展（纯电销）",
                "company": "快赢营销（示例噪音）",
                "industry": "广告营销",
                "scale": "20-99人",
                "stage": "未融资",
                "district": "龙岗区",
                "salary_raw": "6-10K",
                "smin": 6000,
                "smax": 10000,
                "edu": "大专",
                "exp": "经验不限",
                "welfare": ["底薪+高提成"],
                "hr_active": "刚刚活跃",
                "verdict": "yellow",
                "scores": None,
                "total": 0.0,
                "level": "",
                "screen_p1": "filtered",
                "screen_p2": "filtered",
                "reasons_p1": ["命中红线关键词：电销", "薪资上限低于期望区间（12K）"],
                "reasons_p2": ["命中红线关键词：纯销售", "薪资低于期望"],
                "fav_p1": False,
                "jd": "每日电话拓客 150 通，完成季度签单任务。",
                "business_model": "电话推销获客代理。",
                "work_env": "单休、高业绩压力（已被排雷引擎自动拦截）。",
                "icebreaker": "",
                "matrix": [],
            },
            {
                "title": "资深 AI 解决方案架构师（8年+）",
                "company": "宏图计算（示例噪音）",
                "industry": "云计算",
                "scale": "1000-9999人",
                "stage": "已上市",
                "district": "南山区",
                "salary_raw": "35-55K",
                "smin": 35000,
                "smax": 55000,
                "edu": "硕士",
                "exp": "5-10年",
                "welfare": ["双休", "五险一金"],
                "hr_active": "本周活跃",
                "verdict": "yellow",
                "scores": None,
                "total": 0.0,
                "level": "",
                "screen_p1": "filtered",
                "screen_p2": "filtered",
                "reasons_p1": ["经验年限超出当前画像段位（5-10年）"],
                "reasons_p2": ["经验年限超出当前画像段位（5-10年）"],
                "fav_p1": False,
                "jd": "要求 8 年以上大规模分布式算力集群架构经验。",
                "business_model": "公有云与算力服务。",
                "work_env": "规范大厂。",
                "icebreaker": "",
                "matrix": [],
            },
            {
                "title": "驻场项目助理（长期外派）",
                "company": "恒信人力外包（示例噪音）",
                "industry": "人力资源",
                "scale": "100-499人",
                "stage": "不需要融资",
                "district": "罗湖区",
                "salary_raw": "7-9K",
                "smin": 7000,
                "smax": 9000,
                "edu": "本科",
                "exp": "1年以内",
                "welfare": ["五险一金"],
                "hr_active": "离线",
                "verdict": "yellow",
                "scores": None,
                "total": 0.0,
                "level": "",
                "screen_p1": "filtered",
                "screen_p2": "filtered",
                "reasons_p1": ["命中红线关键词：外派/驻场", "薪资低于期望"],
                "reasons_p2": ["命中红线关键词：驻场", "薪资低于期望"],
                "fav_p1": False,
                "jd": "长期派驻甲方现场做行政台账整理。",
                "business_model": "人力派遣外包。",
                "work_env": "外包编制（已被自动排雷过滤）。",
                "icebreaker": "",
                "matrix": [],
            },
            {
                "title": "运营专员（单休电商）",
                "company": "优选贸易（示例噪音）",
                "industry": "电子商务",
                "scale": "20-99人",
                "stage": "未融资",
                "district": "龙岗区",
                "salary_raw": "6-8K",
                "smin": 6000,
                "smax": 8000,
                "edu": "大专",
                "exp": "经验不限",
                "welfare": ["单休", "全勤奖"],
                "hr_active": "今日活跃",
                "verdict": "yellow",
                "scores": None,
                "total": 0.0,
                "level": "",
                "screen_p1": "filtered",
                "screen_p2": "filtered",
                "reasons_p1": ["命中红线：单休", "薪资低于期望"],
                "reasons_p2": ["命中红线：单休", "薪资低于期望"],
                "fav_p1": False,
                "jd": "电商客服及日常店铺上下架维护。",
                "business_model": "传统电商零售。",
                "work_env": "单休轮班（已被自动排雷过滤）。",
                "icebreaker": "",
                "matrix": [],
            },
        ]

        created_jobs: list[Job] = []
        for idx, spec in enumerate(demo_jobs_spec, start=1):
            comp = Company(
                name=spec["company"],
                scale=spec["scale"],
                industry=spec["industry"],
                stage=spec["stage"],
                city="深圳",
                info_source="demo_sandbox",
            )
            db.add(comp)
            db.flush()

            intel = CompanyIntel(
                company_id=comp.id,
                status="completed",
                official_facts_json=json.dumps(
                    [f"企业规模：{spec['scale']}", f"所属行业：{spec['industry']}", f"融资阶段：{spec['stage']}"],
                    ensure_ascii=False,
                ),
                public_findings_json=json.dumps(
                    [
                        {
                            "fact": f"脱敏演示说明：{spec['business_model']}",
                            "source_name": "作品集脱敏演示数据（虚构示例）",
                            "source_url": "",
                        }
                    ],
                    ensure_ascii=False,
                ),
                reputation_signals_json=json.dumps(
                    [
                        {
                            "summary": spec["work_env"],
                            "source_name": "模拟环境评估",
                            "source_url": "",
                            "verified": False,
                        }
                    ],
                    ensure_ascii=False,
                ),
                risk_alerts_json=json.dumps(spec["reasons_p1"], ensure_ascii=False),
                unknown_items_json=json.dumps(["试用期薪资比例与年终奖考核口径建议面试核实"], ensure_ascii=False),
                hr_verify_questions_json=json.dumps(
                    ["请问该岗位日常是偏方案交付还是客户开拓？", "请问团队作息、双休及季度加班情况如何？"],
                    ensure_ascii=False,
                ),
                business_model=spec["business_model"],
                work_environment=spec["work_env"],
                verdict_light=spec["verdict"],
                icebreaker_scripts_json=json.dumps(
                    [spec["icebreaker"]] if spec["icebreaker"] else [],
                    ensure_ascii=False,
                ),
                overall_assessment=f"【演示样本】{spec['company']} 属于「{spec['verdict'].upper()}」评价等级，供在线体验红黄绿灯背调卡片。",
                source_engine="agent",
            )
            db.add(intel)

            job = Job(
                platform="demo",
                encrypt_job_id=f"demo_job_{idx:03d}",
                security_id=f"demo_sec_{idx:03d}",
                title=spec["title"],
                company_id=comp.id,
                city="深圳",
                district=spec["district"],
                salary_raw=spec["salary_raw"],
                salary_min=spec["smin"],
                salary_max=spec["smax"],
                education=spec["edu"],
                experience=spec["exp"],
                welfare_tags_json=json.dumps(spec["welfare"], ensure_ascii=False),
                jd_text=spec["jd"],
                hr_name=f"张经理{idx}" if idx <= 3 else "HR 招聘专员",
                hr_title="招聘负责人",
                hr_active_status=spec["hr_active"],
                source_url="",
                content_hash=_hash(spec["jd"] + spec["title"]),
                screen_status=spec["screen_p1"],
                filter_reasons_json=json.dumps(spec["reasons_p1"], ensure_ascii=False),
            )
            db.add(job)
            db.flush()
            created_jobs.append(job)

            db.add(
                JobPersonaState(
                    job_id=job.id,
                    persona_id=persona1.id,
                    screen_status=spec["screen_p1"],
                    filter_reasons_json=json.dumps(spec["reasons_p1"], ensure_ascii=False),
                    action_status="favorite" if spec["fav_p1"] else "none",
                    action_note="高匹配演示收藏样本" if spec["fav_p1"] else "",
                )
            )
            db.add(
                JobPersonaState(
                    job_id=job.id,
                    persona_id=persona2.id,
                    screen_status=spec["screen_p2"],
                    filter_reasons_json=json.dumps(spec["reasons_p2"], ensure_ascii=False),
                    action_status="none",
                    action_note="",
                )
            )

            if spec["scores"] is not None:
                sc = spec["scores"]
                db.add(
                    JobAnalysis(
                        job_id=job.id,
                        content_hash=job.content_hash,
                        profile_version=1,
                        persona_id=persona1.id,
                        persona_version=1,
                        persona_name=persona1.name,
                        salary_score=sc[0],
                        growth_score=sc[1],
                        match_score=sc[2],
                        stability_score=sc[3],
                        wlb_score=sc[4],
                        total_score=spec["total"],
                        completeness_pct=100.0,
                        recommend_level=spec["level"],
                        summary=f"（脱敏演示分析）该岗位综合匹配 {spec['total']:.1f} 分，与画像「AI 方案转译 × Agent 落地」核心经历高度契合。",
                        strengths_json=json.dumps(
                            ["与 AI Agent 知识库搭建经历高度共鸣", "双休与薪资区间满足期望"],
                            ensure_ascii=False,
                        ),
                        weaknesses_json=json.dumps(["跨行业术语需在面试前快速补齐"], ensure_ascii=False),
                        risks_json=json.dumps(["请向 HR 核实具体工作边界与绩效考核方式"], ensure_ascii=False),
                        interview_questions_json=json.dumps(["团队当前最重要的业务指标是什么？"], ensure_ascii=False),
                        unknown_fields_json=json.dumps([], ensure_ascii=False),
                        work_content_json=json.dumps(
                            {
                                "daily_tasks": ["梳理 B 端客户业务需求并输出方案", "维护标准化行业案例与话术库", "定期复盘项目推进数据"],
                                "core_deliverables": ["解决方案 PPT / Demo", "月度业务复盘报告"],
                                "hidden_reality": "需兼顾技术理解与客户沟通，纯写代码占比低。",
                                "jd_source": "full_jd",
                            },
                            ensure_ascii=False,
                        ),
                        requirements_matrix_json=json.dumps(spec["matrix"], ensure_ascii=False),
                        source_engine="agent",
                    )
                )

        # 5. 预置 1 份高质量零编造定制简历（绑定 Word 原件原位保真）
        top_job = created_jobs[0]
        tailored_text = """林明远
意向岗位：AI 大模型解决方案售前工程师 ｜ AI Agent 知识库落地 · B 端方案转译 · 数据闭环
138-0000-2026 | lin.demo@example.com | 现居深圳 · 可接受短期出差

【核心优势】
- AI Agent 知识库实战：自主搭建内部产品知识库与标准话术工作台并投用，统一销售端讲解口径并支撑自助检索。
- 技术与客户之间的转译层：5 个月从 0 到 1 主笔公司级销售推广手册，覆盖 5 类产品线，可独立完成客户演示与排障答疑。
- 数据闭环与推进能力：将推广计划回收率由 10% 提升至 95%，输出月度分析报告 6 份支撑业务决策。

【AI 应用实践】
内部产品知识库与标准话术工作台 ｜主责 · 自主发起 · 已内部投用
- 业务痛点：产品资料分散在多份文档中，新人上手依赖口头传授，客户答疑响应慢、口径易偏差。
- 落地方案：利用 AI Agent 工作流将全系规格参数、应用场景与维保要点结构化归档，固化标准话术并支持按场景检索。
- 落地成果：部门内部正式投用，销售讲解口径实现统一，新人可自主查阅，手册与客户方案共用单一信源。

【工作经历】
深圳明辰智能设备有限公司 ｜方案策划工程师（方案推广部 · 全职） 2025.06 – 至今
- 客户方案与现场宣讲：输出产品配置与宣讲方案，赴客户现场演示并参与行业展会 4 场。
- 销售推广手册（0→1）：按「参数—场景—卖点」结构重构产品介绍逻辑，主笔 5 类产品参数解读与竞品对比。
- 推广数据复盘闭环：建立月度推广计划上报模板，统一字段与节点，回收率由 10% 提升至 95%，输出月度报告 6 份。
- 设备台账管理：负责 30 台（套）演示样机出入库登记与台账核对，做到账实一致、全流程可追溯。

【技能与工具】
- 产品与市场：推广手册编写、技术参数转译、卖点提炼、竞品对比、方案宣讲、展会执行
- 数据与工具：推广数据复盘、模板设计、Excel、PPT、Word、AI Agent 辅助工作流

【教育背景】
华南示范学院 ｜网络与新媒体（本科） 2021.09 – 2025.06
荣誉：创新创业大赛省级二等奖 ｜ 全国大学生广告艺术大赛入围奖 · 证书：CET-4"""

        sub_slot = next((s for s in slots if "方案策划工程师" in s["text"] and not s["locked"]), None)
        patches = []
        if sub_slot:
            patches.append(
                {
                    "slot_id": sub_slot["slot_id"],
                    "original_text": sub_slot["text"],
                    "new_text": "意向岗位：AI 大模型解决方案售前工程师 ｜ AI Agent 知识库落地 · B 端方案转译 · 数据闭环",
                    "reason": "前置目标岗位名称，突出 AI 售前核心匹配标签",
                }
            )

        rv = ResumeVersion(
            base_resume_id=resume.id,
            persona_id=persona1.id,
            job_id=top_job.id,
            version_name="星云智能科技 · AI 大模型解决方案售前工程师（演示精改版）",
            target_role=top_job.title,
            target_company="星云智能科技",
            tailored_text=tailored_text,
            change_highlights_json=json.dumps(
                [
                    {
                        "section": "头部定位",
                        "before_hint": "方案策划工程师（智能硬件）｜产品资料体系 · 推广数据复盘 · AI 工作流落地",
                        "after_hint": "意向岗位：AI 大模型解决方案售前工程师 ｜ AI Agent 知识库落地 · B 端方案转译 · 数据闭环",
                        "reason": "直击大模型售前关注点，首屏凸显 Agent 知识库与 B 端转译能力。",
                    },
                    {
                        "section": "模块顺序",
                        "before_hint": "工作经历在前，AI 应用实践在后",
                        "after_hint": "将「AI 应用实践」前置到「工作经历」之前",
                        "reason": "让 HR 6 秒内先看到已内部投用的 AI 知识库案例，提升约面率。",
                    },
                ],
                ensure_ascii=False,
            ),
            matched_keywords_json=json.dumps(["AI", "Agent", "知识库", "方案", "演示", "数据", "闭环", "话术"], ensure_ascii=False),
            unmatched_gaps_json=json.dumps(["[硬性缺口] 大模型底层微调或 GPU 部署（严禁编造，面试强调业务型售前价值）"], ensure_ascii=False),
            truthfulness_checklist_json=json.dumps(
                ["全部公司、时间、学历与数字（5 个月 / 5 类 / 10%→95% / 6 份 / 30 台 / 4 场）均源自原版简历。", "真实性哨兵已核验无新增数字指标。"],
                ensure_ascii=False,
            ),
            docx_patches_json=json.dumps(patches, ensure_ascii=False),
            preserve_original_layout=True,
            status="ready",
            source_engine="agent",
            note="在线演示样本：支持查看左右 Diff、人工微调重算、下载原位保真 Word 与 PDF。",
        )
        db.add(rv)
        db.flush()

        # 物化演示版 .docx 与 .pdf（若无浏览器则仅落盘 .docx）
        rv.base_resume = resume
        try:
            docx_rel, pdf_rel, _mode = materialize_version_files(rv, mask_pii=False)
            rv.exported_docx_path = docx_rel
            rv.exported_pdf_path = pdf_rel
        except Exception:
            from app.services.resume_exporter import render_version_docx

            d_bytes, _ = render_version_docx(rv, mask_pii=False)
            out_docx = settings.tailored_exports_dir / f"v{rv.id}_demo_tailored.docx"
            out_docx.write_bytes(d_bytes)
            rv.exported_docx_path = out_docx.relative_to(settings.data_path).as_posix()

        # 6. 2 条演示投递队列记录（1 待确认 + 1 面试中）
        db.add(
            DeliveryRecord(
                job_id=top_job.id,
                persona_id=persona1.id,
                resume_version_id=rv.id,
                status="pending_confirm",
                greeting_message=demo_jobs_spec[0]["icebreaker"],
                attachment_docx_path=rv.exported_docx_path,
                attachment_pdf_path=rv.exported_pdf_path,
                note="可点击下方「确认投递」体验模拟发送闭环（演示模式不触碰真实招聘平台）",
            )
        )
        db.add(
            DeliveryRecord(
                job_id=created_jobs[1].id,
                persona_id=persona1.id,
                resume_version_id=rv.id,
                status="interview",
                greeting_message=demo_jobs_spec[1]["icebreaker"],
                attachment_docx_path=rv.exported_docx_path,
                attachment_pdf_path=rv.exported_pdf_path,
                sent_at=now - timedelta(days=2),
                note="演示记录：已约下周二 14:30 一面（业务负责人面）",
            )
        )

        # 7. 记录 1 条演示任务轨迹 + 每日推荐 ID
        db.add(
            SearchTask(
                task_type="demo_seed",
                status="completed",
                params_json=json.dumps({"keywords": ["AI解决方案", "AI产品运营"], "city": "深圳"}, ensure_ascii=False),
                total_count=len(created_jobs),
                processed_count=len(created_jobs),
            )
        )
        if app_settings is not None:
            app_settings.daily_recommend_job_ids_json = json.dumps(
                [created_jobs[0].id, created_jobs[1].id, created_jobs[2].id], ensure_ascii=False
            )

        db.commit()
        return {
            "seeded": True,
            "jobs": len(created_jobs),
            "personas": 2,
            "resume_versions": 1,
            "deliveries": 2,
        }
