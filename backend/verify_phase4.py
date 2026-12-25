from __future__ import annotations

import io
import json
import sys

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import select

from app.db import SessionLocal
from app.errors import AppError
from app.main import app
from app.models import CompanyIntel, Job, JobAction, JobAnalysis, Resume
from app.services.pii import redact_pii, restore_pii
from app.services.resume_parser import parse_resume_bytes
from app.services.scoring import compute_weighted_score


def test_unit_logic() -> None:
    # 1. Weighted scoring math (unknown dimensions excluded from denominator)
    s_full = compute_weighted_score(
        salary_score=20, growth_score=20, match_score=16, stability_score=12, wlb_score=12
    )
    assert s_full["completeness_pct"] == 100.0
    assert s_full["total_score"] == 80.0
    assert s_full["recommend_level"] == "强烈推荐"

    s_partial = compute_weighted_score(
        salary_score=20, growth_score=None, match_score=16, stability_score=12, wlb_score=None
    )
    assert s_partial["completeness_pct"] == 60.0
    assert s_partial["total_score"] == 80.0
    assert "职业发展" in s_partial["unknown_fields"]
    assert "工作生活平衡" in s_partial["unknown_fields"]
    print("UNIT_SCORING: OK")

    # 2. PII redaction & restoration
    raw = "张三，手机 13812345678，邮箱 test@example.com，微信号: zhangsan_wx"
    redacted, mapping = redact_pii(raw, extra_names=["张三"])
    assert "13812345678" not in redacted
    assert "test@example.com" not in redacted
    assert "zhangsan_wx" not in redacted
    assert "张三" not in redacted
    assert restore_pii(redacted, mapping) == raw
    print("UNIT_PII_REDACT: OK")

    # 3. Resume parser (.txt + .docx with table + empty .pdf error)
    ft, txt = parse_resume_bytes("sample.txt", "项目推进与跨部门协调经验丰富".encode("utf-8"))
    assert ft == "txt" and "跨部门协调" in txt

    doc = Document()
    doc.add_paragraph("测试简历：方案策划工程师")
    tbl = doc.add_table(rows=1, cols=2)
    tbl.cell(0, 0).text = "核心优势"
    tbl.cell(0, 1).text = "需求拆解与交付管控"
    buf = io.BytesIO()
    doc.save(buf)
    ft2, txt2 = parse_resume_bytes("sample.docx", buf.getvalue())
    assert ft2 == "docx" and "方案策划工程师" in txt2 and "需求拆解与交付管控" in txt2

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    pdf_buf = io.BytesIO()
    writer.write(pdf_buf)
    try:
        parse_resume_bytes("scan.pdf", pdf_buf.getvalue())
        raise AssertionError("Expected PDF_NO_TEXT error")
    except AppError as exc:
        assert exc.code == "PDF_NO_TEXT"
    print("UNIT_RESUME_PARSER: OK")


def test_end_to_end_preserving_real_jobs() -> None:
    smoke_resume_id: int | None = None
    smoke_analysis_ids: list[int] = []
    smoke_company_id: int | None = None
    smoke_job_id: int | None = None
    prev_action_status: str | None = None

    with TestClient(app) as client:
        # Confirm Phase 3 real Shenzhen jobs are preserved
        jobs_resp = client.get("/api/jobs?city=深圳&page_size=20").json()
        assert jobs_resp["ok"] is True
        real_count = jobs_resp["meta"]["total"]
        print("REAL_JOBS_PRESERVED:", real_count)
        assert real_count >= 5, f"Expected >=5 real jobs, got {real_count}"

        first_job = jobs_resp["data"][0]
        smoke_job_id = first_job["id"]
        smoke_company_id = first_job["company"]["id"] if first_job.get("company") else None
        prev_action_status = first_job["action_status"]

        # 1. Upload smoke DOCX resume
        doc = Document()
        doc.add_paragraph("测试候选人：3年方案策划与项目推进经验，熟悉跨部门沟通协调。")
        buf = io.BytesIO()
        doc.save(buf)
        up = client.post(
            "/api/resumes/upload",
            files={"file": ("smoke_resume.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"name": "__SMOKE_TEST_RESUME__", "is_primary": "false"},
        )
        assert up.status_code == 200, up.text
        smoke_resume_id = up.json()["data"]["id"]

        # 2. Extract persona in agent mode -> returns copyable prompt
        ep = client.post(f"/api/resumes/{smoke_resume_id}/extract-persona")
        assert ep.status_code == 200, ep.text
        assert ep.json()["data"]["mode"] == "agent"
        assert f"/api/resumes/{smoke_resume_id}" in ep.json()["data"]["agent_prompt"]

        # 3. Ingest persona via Agent endpoint
        ip = client.post(
            "/api/agent/ingest/persona",
            json={
                "resume_id": smoke_resume_id,
                "name": "__SMOKE_PERSONA__",
                "positioning_summary": "跨部门推进与方案统筹",
                "core_strengths": [{"skill": "项目推进", "evidence": "3年方案策划与项目推进经验"}],
                "target_job_families": [
                    {"family_name": "项目运营", "reason": "可迁移统筹能力", "search_keywords": ["项目运营", "PMO"]}
                ],
                "avoid_red_flags": ["纯电销"],
                "recommended_keywords": ["项目运营", "PMO"],
                "source_engine": "agent",
                "activate": True,
            },
        )
        assert ip.status_code == 200, ip.text
        persona_id = ip.json()["data"]["id"]

        # 4. Trigger analysis in agent mode -> queues job and returns prompt
        tr1 = client.post(
            "/api/analyses/trigger",
            json={"job_ids": [smoke_job_id], "persona_id": persona_id},
        )
        assert tr1.status_code == 200, tr1.text
        assert smoke_job_id in tr1.json()["data"]["queued_job_ids"]

        # 5. Ingest analysis -> server recomputes weighted score with unknown wlb/growth
        ia = client.post(
            "/api/agent/ingest/analyses",
            json={
                "items": [
                    {
                        "job_id": smoke_job_id,
                        "persona_id": persona_id,
                        "salary_score": 20,
                        "growth_score": None,
                        "match_score": 16,
                        "stability_score": 12,
                        "wlb_score": None,
                        "summary": "冒烟测试评估",
                        "strengths": ["匹配度良好"],
                        "interview_questions": ["是否双休"],
                        "source_engine": "agent",
                    }
                ]
            },
        )
        assert ia.status_code == 200, ia.text
        saved_an = ia.json()["data"][0]
        smoke_analysis_ids.append(saved_an["id"])
        assert saved_an["total_score"] == 80.0
        assert saved_an["completeness_pct"] == 60.0
        assert saved_an["persona_id"] == persona_id

        # 6. Second trigger on same job & persona -> hits cache!
        tr2 = client.post(
            "/api/analyses/trigger",
            json={"job_ids": [smoke_job_id], "persona_id": persona_id},
        )
        assert tr2.status_code == 200, tr2.text
        assert smoke_job_id in tr2.json()["data"]["skipped_cached_ids"]
        assert len(tr2.json()["data"]["queued_job_ids"]) == 0
        print("E2E_ANALYSIS_CACHE_HIT: OK")

        # 7. Company intel request + ingest + pending check
        if smoke_company_id is not None:
            rq = client.post(f"/api/companies/{smoke_company_id}/intel/request")
            assert rq.status_code == 200, rq.text
            assert rq.json()["data"]["status"] == "pending"

            pend = client.get("/api/agent/pending").json()["data"]
            assert any(c["company_id"] == smoke_company_id for c in pend["pending_companies"])

            ci = client.post(
                "/api/agent/ingest/company-intel",
                json={
                    "company_id": smoke_company_id,
                    "official_facts": ["来自 BOSS 公开页测试"],
                    "public_findings": [
                        {
                            "fact": "官网公开信息示例",
                            "source_name": "测试官网",
                            "source_url": "https://example.com",
                        }
                    ],
                    "reputation_signals": [],
                    "risk_alerts": [],
                    "unknown_items": ["是否双休"],
                    "hr_verify_questions": ["请问工作时间安排"],
                    "overall_assessment": "冒烟测试通过",
                    "source_engine": "agent",
                },
            )
            assert ci.status_code == 200, ci.text
            assert ci.json()["data"]["status"] == "completed"
            print("E2E_COMPANY_INTEL: OK")

        # 8. Overview reflects new fields
        ov = client.get("/api/overview").json()["data"]
        assert "resumes_count" in ov and "active_persona" in ov
        print("E2E_OVERVIEW_FIELDS: OK")

    # Clean up ONLY smoke-test artifacts (keep all 5 real Shenzhen jobs spotless!)
    with SessionLocal() as db:
        for aid in smoke_analysis_ids:
            row = db.get(JobAnalysis, aid)
            if row is not None:
                db.delete(row)
        if smoke_resume_id is not None:
            r = db.get(Resume, smoke_resume_id)
            if r is not None:
                db.delete(r)  # cascades persona
        if smoke_company_id is not None:
            ci_row = db.execute(
                select(CompanyIntel).where(CompanyIntel.company_id == smoke_company_id)
            ).scalar_one_or_none()
            if ci_row is not None:
                db.delete(ci_row)
        if smoke_job_id is not None and prev_action_status is not None:
            act = db.execute(
                select(JobAction).where(JobAction.job_id == smoke_job_id)
            ).scalar_one_or_none()
            if act is not None:
                act.status = prev_action_status
        db.commit()
    print("PHASE4_BACKEND_VERIFY_PASSED")


def main() -> None:
    test_unit_logic()
    test_end_to_end_preserving_real_jobs()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("PHASE4_VERIFY_FAILED:", repr(exc), file=sys.stderr)
        raise
