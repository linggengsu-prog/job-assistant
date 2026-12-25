from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Company, Job  # noqa: E402
from app.services.page_parser import parse_boss_page_text  # noqa: E402

SAMPLE_BOSS_PAGE = """
首页
推荐
职位
公司
APP
登录
注册
招聘中
方案策划工程师（测试验证）
10-15K·13薪
深圳·南山区  经验不限  本科
立即沟通
感兴趣
五险一金
双休
年终奖
餐补
职位描述
岗位职责：
1、负责硬科技产品方案手册从0到1撰写；
2、对接跨部门研发与市场团队，完成销售赋能材料与项目跟进；
3、搭建内部知识库，提升信息回收效率。
任职要求：
1、本科及以上学历，具备良好的逻辑转译与文档撰写能力；
2、熟悉 Office、AI 工具者优先。
陈女士 · 招聘主管
刚刚活跃
工作地址
深圳市南山区科技园南区某大厦12F
查看地图
公司信息
示例烟雾测试科技有限验证公司
B轮
100-499人
计算机软件
违法和不良信息举报电话 400-000-0000
京ICP备14013441号-5
Copyright 2026 BOSS直聘APP
"""


def main() -> None:
    # 1. Unit test parser
    parsed = parse_boss_page_text(
        SAMPLE_BOSS_PAGE,
        source_url="https://www.zhipin.com/job_detail/smokeTestEncryptId999.html",
    )
    assert parsed["title"] == "方案策划工程师（测试验证）", f"bad title: {parsed}"
    assert parsed["salary_raw"] == "10-15K·13薪", f"bad salary: {parsed}"
    assert parsed["city"] == "深圳" and parsed["district"] == "南山区", f"bad loc: {parsed}"
    assert parsed["experience"] == "经验不限", f"bad exp: {parsed}"
    assert parsed["education"] == "本科", f"bad edu: {parsed}"
    assert "五险一金" in parsed["welfare_tags"] and "双休" in parsed["welfare_tags"], parsed
    assert parsed["hr_name"] == "陈女士", f"bad hr: {parsed}"
    assert parsed["hr_active_status"] == "刚刚活跃", f"bad active: {parsed}"
    assert parsed["company_scale"] == "100-499人", f"bad scale: {parsed}"
    assert parsed["company_stage"] == "B轮", f"bad stage: {parsed}"
    assert "京ICP备" not in parsed["jd_text"], "footer leaked into jd_text"
    assert "岗位职责" in parsed["jd_text"], "jd_text missing duties"
    assert parsed["encrypt_job_id"] == "smokeTestEncryptId999", parsed
    print("[PASS] parse_boss_page_text unit check")

    # 2. Check missing-field honesty (must not fabricate salary/company)
    minimal = parse_boss_page_text("岗位职责：\n1. 负责整理产品资料与项目跟进文档，协助跨部门协调。")
    assert minimal["salary_raw"] == "", f"fabricated salary: {minimal}"
    assert minimal["company_name"] == "", f"fabricated company: {minimal}"
    assert "整理产品资料" in minimal["jd_text"], f"lost pure JD snippet: {minimal}"
    print("[PASS] parse_boss_page_text pure-JD snippet & no-fabrication check")

    # 2b. Test REAL unlogged BOSS full page sample from job #27 (领星)
    sample_27 = Path(
        r"C:\Users\Administrator\.gemini\antigravity\brain\6c3e20d9-6dc8-4358-ba49-1f6932f68f51\scratch\real_boss_unlogged_27.txt"
    )
    if sample_27.is_file():
        real_raw = sample_27.read_text(encoding="utf-8")
        r27 = parse_boss_page_text(real_raw)
        assert r27["is_login_wall"] is True, f"missed login wall: {r27}"
        assert r27["is_full_page"] is True, f"missed full page: {r27}"
        assert r27["jd_text"] == "", f"polluted jd_text from login wall: {r27['jd_text'][:200]}"
        assert r27["company_full_name"] == "深圳市领星网络科技有限公司", r27
        assert r27["legal_representative"] == "付博", r27
        assert r27["work_address"] == "深圳南山区创智云城-A7栋35-36楼", r27
        assert len(r27["warnings"]) >= 1, r27
        for redundant in ("五险", "零食", "下午茶", "团建"):
            assert redundant not in r27["welfare_tags"], f"redundant tag {redundant}: {r27['welfare_tags']}"
        print(f"[PASS] REAL unlogged #27 page blocked from polluting JD (filtered {r27['noise_lines_removed']} noise lines)")

    lock_path = Path.home() / ".boss-agent" / "cdp_risk_lock.json"
    lock_before = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None

    client = TestClient(app)

    # 2c. Test parse-preview and boss/open-url whitelist
    r_prev = client.post(
        "/api/jobs/parse-preview",
        json={"raw_text": SAMPLE_BOSS_PAGE, "source_url": ""},
    )
    assert r_prev.status_code == 200 and r_prev.json()["ok"], r_prev.text
    assert r_prev.json()["data"]["parsed"]["title"] == "方案策划工程师（测试验证）"
    print("[PASS] POST /api/jobs/parse-preview")

    r_bad_url = client.post("/api/boss/open-url", json={"url": "https://evil.example.com/job"})
    assert r_bad_url.status_code == 400 and not r_bad_url.json()["ok"], r_bad_url.text
    print("[PASS] POST /api/boss/open-url rejects non-zhipin domain (400)")

    # Verify job #27 is cleaned and keeps latest_analysis
    r_j27 = client.get("/api/jobs/27")
    assert r_j27.status_code == 200 and r_j27.json()["ok"], r_j27.text
    j27 = r_j27.json()["data"]
    assert j27["has_full_jd"] is False, "job #27 should have empty jd_text after cleanup"
    assert j27["latest_analysis"] is not None, "job #27 lost latest_analysis after cleanup"
    for redundant in ("五险", "零食", "下午茶", "团建"):
        assert redundant not in j27["welfare_tags"], f"job #27 redundant welfare: {j27['welfare_tags']}"
    print("[PASS] job #27 cleaned, welfare deduped, latest_analysis intact")

    # 3. Settings check
    r_set = client.get("/api/settings")
    assert r_set.status_code == 200 and r_set.json()["ok"]
    sdata = r_set.json()["data"]
    assert "prefer_cdp_browser" in sdata and "cdp_url" in sdata, sdata
    print(f"[PASS] GET /api/settings prefer_cdp_browser={sdata['prefer_cdp_browser']} cdp_url={sdata['cdp_url']}")

    # 4. Status read-only check (risk_lock + cdp_available)
    r_st = client.get("/api/boss/status?live=false")
    assert r_st.status_code == 200 and r_st.json()["ok"]
    st = r_st.json()["data"]
    assert "risk_lock" in st and "cdp_available" in st, st
    assert "unlock_command" in st["risk_lock"], st["risk_lock"]
    print(
        f"[PASS] GET /api/boss/status risk_locked={st['risk_lock']['risk_locked']} "
        f"cdp_available={st['cdp_available']}"
    )

    # Ensure risk lock file was NOT altered or deleted
    lock_after = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    assert lock_before == lock_after, "cdp_risk_lock.json was unexpectedly modified!"
    print("[PASS] cdp_risk_lock.json untouched (strict read-only)")

    # 5. import-paste + paste-page smoke test (with guaranteed cleanup)
    smoke_job_id = None
    smoke_comp_id = None
    try:
        r_imp = client.post(
            "/api/jobs/import-paste",
            json={
                "raw_text": SAMPLE_BOSS_PAGE,
                "source_url": "https://www.zhipin.com/job_detail/smokeTestEncryptId999.html",
            },
        )
        assert r_imp.status_code == 200 and r_imp.json()["ok"], r_imp.text
        imp_data = r_imp.json()["data"]
        smoke_job_id = imp_data["job"]["id"]
        smoke_comp_id = imp_data["job"]["company"]["id"] if imp_data["job"]["company"] else None
        assert imp_data["job"]["title"] == "方案策划工程师（测试验证）"
        assert imp_data["job"]["has_full_jd"] is True
        print(f"[PASS] POST /api/jobs/import-paste created={imp_data['created']} job_id={smoke_job_id}")

        r_pp = client.post(
            f"/api/jobs/{smoke_job_id}/paste-page",
            json={
                "raw_text": SAMPLE_BOSS_PAGE + "\n定期体检\n",
                "source_url": "https://www.zhipin.com/job_detail/smokeTestEncryptId999.html",
            },
        )
        assert r_pp.status_code == 200 and r_pp.json()["ok"], r_pp.text
        pp_data = r_pp.json()["data"]
        assert "定期体检" in pp_data["job"]["welfare_tags"], pp_data["job"]["welfare_tags"]
        print(f"[PASS] POST /api/jobs/{smoke_job_id}/paste-page extracted={pp_data['extracted_fields']}")
    finally:
        if smoke_job_id or smoke_comp_id:
            with SessionLocal() as db:
                if smoke_job_id:
                    sj = db.get(Job, smoke_job_id)
                    if sj is not None:
                        db.delete(sj)
                if smoke_comp_id:
                    sc = db.get(Company, smoke_comp_id)
                    if sc is not None and not sc.jobs:
                        db.delete(sc)
                db.commit()
            print("[PASS] cleaned up synthetic smoke job & company")

    # 6. Verify 13/13 qualified jobs & 32 total real jobs preserved
    r_q = client.get("/api/jobs?screen_status=qualified&page_size=50")
    assert r_q.status_code == 200 and r_q.json()["ok"]
    q_meta = r_q.json()["meta"]
    q_jobs = r_q.json()["data"]
    assert q_meta["qualified_count"] == 13, f"expected 13 qualified, got {q_meta}"
    assert q_meta["filtered_count"] == 19, f"expected 19 filtered, got {q_meta}"
    missing_analysis = [j["id"] for j in q_jobs if j.get("latest_analysis") is None]
    missing_intel = [
        j["id"]
        for j in q_jobs
        if not j.get("company") or j["company"].get("intel_status") != "completed"
    ]
    assert not missing_analysis, f"qualified jobs missing analysis: {missing_analysis}"
    assert not missing_intel, f"qualified jobs missing completed intel: {missing_intel}"
    print(f"[PASS] 13/13 qualified jobs have analysis + completed company intel; 19 filtered preserved (32 total)")

    # Print summary table
    print("\n=== ALL 13 QUALIFIED JOBS ===")
    for j in sorted(q_jobs, key=lambda x: -(x["latest_analysis"]["total_score"] if x["latest_analysis"] else 0)):
        a = j["latest_analysis"]
        print(
            json.dumps(
                {
                    "id": j["id"],
                    "company": j["company"]["name"],
                    "title": j["title"],
                    "salary": j["salary_raw"],
                    "light": j["company"]["intel_verdict_light"],
                    "score": a["total_score"],
                    "pct": a["completeness_pct"],
                    "level": a["recommend_level"],
                    "jd": "full" if j["has_full_jd"] else "summary",
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
