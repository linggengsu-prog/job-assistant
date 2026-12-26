"""V2.3 端到端验证脚本（完全隔离临时 SQLite 库，绝不触碰用户真实 data/）。"""

from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

TMP_DIR = Path(tempfile.mkdtemp(prefix="ja_v23_verify_"))
os.environ["DATA_DIR"] = str(TMP_DIR)
os.environ["DEMO_MODE"] = "false"

try:
    from fastapi.testclient import TestClient

    from app.db import SessionLocal
    from app.main import app
    from app.models import AppSettings, CapabilityPersona, JobAnalysis, Resume
    from app.services.auto_collector import assess_collect_risk
    from app.services.batch_ingest import parse_boss_list_page, parse_spreadsheet_jobs
    from app.services.resume_parser import hash_text

    # 1. 测试 BOSS 列表页整页批量粘贴解析
    sample_list_text = """
    首页
    职位
    公司
    搜索职位、公司
    AI产品运营（2026届）
    12-18K·13薪
    深圳·南山区·科技园
    经验不限 本科
    星辰智能
    人工智能·B轮·100-499人
    张女士·招聘经理 今日活跃
    双休 五险一金 定期体检

    解决方案售前助理
    10-15K
    深圳·福田区
    1年以内 本科
    领航云科
    计算机软件·C轮·1000-9999人
    王先生·HRBP 刚刚活跃
    带薪年假 餐补 年终奖

    BOSS直聘严禁用人单位和招聘者用户做出任何损害求职者合法权益的违法违规行为
    """
    parsed_list = parse_boss_list_page(sample_list_text, default_city="深圳")
    assert parsed_list["parsed_count"] == 2, f"Expected 2 jobs, got {parsed_list}"
    assert parsed_list["items"][0]["salary_raw"] == "12-18K·13薪"
    assert parsed_list["items"][0]["company_name"] == "星辰智能"
    assert parsed_list["items"][1]["title"] == "解决方案售前助理"
    print("[PASS] 1. BOSS list-page parser (2 cards parsed, noise removed)")

    # 2. 测试纯标准库 .xlsx + .csv 解析
    def make_minimal_xlsx() -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "[Content_Types].xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
                "</Types>",
            )
            zf.writestr(
                "xl/sharedStrings.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="6" uniqueCount="6">'
                "<si><t>岗位名称</t></si><si><t>公司</t></si><si><t>薪资</t></si>"
                "<si><t>渠道运营专员</t></si><si><t>示例数据公司</t></si><si><t>11-16K</t></si>"
                "</sst>",
            )
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
                '<row r="2"><c r="A2" t="s"><v>3</v></c><c r="B2" t="s"><v>4</v></c><c r="C2" t="s"><v>5</v></c></row>'
                "</sheetData></worksheet>",
            )
        return buf.getvalue()

    xlsx_parsed = parse_spreadsheet_jobs("jobs.xlsx", make_minimal_xlsx(), default_city="深圳")
    assert len(xlsx_parsed["items"]) == 1, xlsx_parsed
    assert xlsx_parsed["items"][0]["title"] == "渠道运营专员"
    assert xlsx_parsed["items"][0]["company_name"] == "示例数据公司"

    csv_bytes = "职位名称,公司名称,薪资,平台,岗位职责\nAI知识库运营,测试智云,14-20K,猎聘,负责RAG知识库与SOP运营\n".encode("utf-8-sig")
    csv_parsed = parse_spreadsheet_jobs("multi.csv", csv_bytes, default_city="深圳")
    assert len(csv_parsed["items"]) == 1 and csv_parsed["items"][0]["platform"] == "liepin"
    print("[PASS] 2. Stdlib .xlsx (sharedStrings) & .csv (UTF-8-BOM) parsers")

    # 3. API 端到端测试：导入 + 漂移检测 + 二次校对 + 风险评估
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["ok"] and health["data"]["version"] == "2.3.0-v23-recalibrate", health
        print("[PASS] 3. /api/health reports 2.3.0-v23-recalibrate")

        # 创建测试简历与画像
        with SessionLocal() as db:
            r = Resume(
                name="测试通用简历",
                raw_text="擅长方案策划、项目管理、Excel数据分析、跨部门沟通与SOP沉淀。",
                content_hash=hash_text("擅长方案策划、项目管理、Excel数据分析、跨部门沟通与SOP沉淀。"),
                is_primary=True,
            )
            db.add(r)
            db.flush()
            p = CapabilityPersona(
                resume_id=r.id,
                name="方案与运营测试画像",
                positioning_summary="技术转译 × 运营闭环",
                recommended_keywords_json='["AI产品运营","解决方案"]',
                target_city="深圳",
                salary_min=8000,
                salary_max=15000,
                experience_tier="entry",
                graduation_year="2026",
                major_category="media_biz",
                source_resume_hash=r.content_hash,
                persona_version=1,
                is_active=True,
            )
            db.add(p)
            db.commit()
            resume_id = r.id
            persona_id = p.id

        # 批量列表导入
        res_list = client.post(
            "/api/jobs/import-list",
            json={"raw_text": sample_list_text, "default_city": "深圳"},
        ).json()
        assert res_list["ok"] and res_list["data"]["new_count"] == 2, res_list

        # 表格导入
        res_tbl = client.post(
            "/api/jobs/import-table",
            files={"file": ("multi.csv", csv_bytes, "text/csv")},
            data={"default_city": "深圳"},
        ).json()
        assert res_tbl["ok"] and res_tbl["data"]["new_count"] == 1, res_tbl

        # CSV 模板下载
        tpl = client.get("/api/jobs/import-template.csv")
        assert tpl.status_code == 200 and tpl.content.startswith(b"\xef\xbb\xbf")
        print("[PASS] 4. /import-list, /import-table, /import-template.csv OK")

        # 模拟给第 1 条岗位写一条历史分析，然后修改简历触发漂移
        first_job_id = res_list["data"]["job_ids"][0]
        with SessionLocal() as db:
            db.add(
                JobAnalysis(
                    job_id=first_job_id,
                    content_hash="old_job_hash",
                    profile_version=1,
                    persona_id=persona_id,
                    persona_version=1,
                    persona_name="方案与运营测试画像",
                    total_score=82.0,
                    completeness_pct=60.0,
                    recommend_level="建议了解",
                )
            )
            db.commit()

        # 更新简历文本 → content_hash 变动 → 检查漂移报警
        upd_r = client.put(
            f"/api/resumes/{resume_id}",
            json={
                "name": "测试通用简历 v2",
                "raw_text": "新增AI Agent工作流与RAG知识库搭建经验，擅长Python自动化、方案策划与SOP沉淀。",
                "is_primary": True,
            },
        ).json()
        assert upd_r["ok"], upd_r

        st_before = client.get("/api/recalibrate/status").json()["data"]
        assert st_before["resume_drifted"] is True, st_before
        assert st_before["stale_analyses_count"] >= 1, st_before
        assert st_before["needs_cold_start"] is True, st_before
        assert len(st_before["boss_search_links"]) >= 1, st_before
        print("[PASS] 5. Content-hash drift detection & cold-start trigger OK")

        # 执行 1 秒本地二次校对
        rec = client.post("/api/recalibrate/run", json={}).json()["data"]
        assert rec["old_version"] == 1 and rec["new_version"] == 2, rec
        assert rec["resume_hash_changed"] is True, rec
        assert rec["workspace_health"]["resume_drifted"] is False, rec
        assert len(rec["coverage_board"]) >= 2, rec
        assert "AI" in rec["skill_tokens_sample"] or "RAG" in rec["skill_tokens_sample"], rec
        assert rec["agent_re_eval_prompt"], rec
        print("[PASS] 6. Local recalibration & skill×JD coverage board OK")

        # 验证 /api/overview 附带 workspace_health
        ov = client.get("/api/overview").json()["data"]
        assert "workspace_health" in ov and ov["workspace_health"]["persona_version"] == 2, ov
        print("[PASS] 7. /api/overview includes workspace_health")

        # 验证零浪费扩样风险评估：120m / per_run=15 / daily_cap=45 应为 green
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            cfg.auto_collect_enabled = True
            cfg.auto_collect_interval_min = 120
            cfg.auto_collect_per_run = 15
            cfg.auto_collect_daily_cap = 45
            cfg.auto_collect_start_hour = 9
            cfg.auto_collect_end_hour = 21
            ra = assess_collect_risk(cfg, risk_locked=False)
            assert ra["level"] == "green", ra
            assert ra["est_daily_requests"] == 3, ra
        ac_put = client.put(
            "/api/auto-collect",
            json={
                "enabled": False,
                "interval_min": 120,
                "per_run": 15,
                "daily_cap": 45,
                "keywords": ["AI产品运营"],
                "start_hour": 9,
                "end_hour": 21,
            },
        ).json()
        assert ac_put["ok"] and ac_put["data"]["per_run"] == 15 and ac_put["data"]["daily_cap"] == 45, ac_put
        print("[PASS] 8. Zero-waste auto-collect risk assessment (120m/15/45 = green, 3 req/day)")

    print("\nALL 8/8 V2.3 VERIFICATION CHECKS PASSED!")
finally:
    shutil.rmtree(TMP_DIR, ignore_errors=True)
