from __future__ import annotations

import io
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
os.chdir(str(ROOT))

from docx import Document  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.pii import mask_resume_contacts, redact_pii  # noqa: E402


def main() -> None:
    print("=== V2.0 路线 A 端到端验证 ===")

    # 1. PII 脱敏增强验证（含连字符手机号，使用虚构测试号）
    sample_contact = "测试候选人\n138-0013-8000 | demo_user@example.com | 现居深圳\n微信：abc_12345"
    redacted, mapping = redact_pii(sample_contact)
    assert "138-0013-8000" not in redacted and "demo_user@example.com" not in redacted, f"redact_pii failed: {redacted}"
    assert len(mapping) >= 3, f"expected >=3 masked tokens, got {mapping}"
    masked = mask_resume_contacts(sample_contact)
    assert "138-****-8000" in masked, f"unexpected phone mask: {masked}"
    assert "***@***.com" in masked, f"unexpected email mask: {masked}"
    assert "abc_12345" not in masked, f"wechat leaked: {masked}"
    print("[PASS] 1. PII 连字符手机号/邮箱/微信脱敏增强")

    with TestClient(app) as client:
        # 2. 健康检查
        r = client.get("/api/health")
        assert r.status_code == 200 and r.json()["ok"] is True
        print(f"[PASS] 2. 健康检查正常：{r.json()['data']['version']}")

        # 3. 定向定制上下文（针对 #22 示例岗位）
        r = client.get("/api/resume-versions/context/22")
        assert r.status_code == 200 and r.json()["ok"] is True
        ctx = r.json()["data"]
        base_id = ctx["base_resume"]["id"]
        assert ctx["job"]["title"], "job title missing"
        print(
            f"[PASS] 3. 获取定制上下文成功：Resume #{base_id} × Job #22 {ctx['job']['company_name']} · {ctx['job']['title']}"
        )

        # 4. Agent 模式生成指令
        r = client.post(
            "/api/resume-versions/tailor",
            json={"job_id": 22, "base_resume_id": base_id, "create_local_draft": False},
        )
        assert r.status_code == 200 and r.json()["ok"] is True
        tailor_agent = r.json()["data"]
        assert tailor_agent["mode"] == "agent"
        assert "零编造红线" in tailor_agent["agent_prompt"]
        print("[PASS] 4. Agent 协同模式返回带零编造红线的定向改写指令")

        # 5. 生成纯本地对齐初稿
        r = client.post(
            "/api/resume-versions/tailor",
            json={"job_id": 22, "base_resume_id": base_id, "create_local_draft": True},
        )
        assert r.status_code == 200 and r.json()["ok"] is True
        local_data = r.json()["data"]
        assert local_data["mode"] == "local_rule"
        tmp_id = local_data["version"]["id"]
        assert local_data["truthfulness_audit"]["passed_basic_check"] is True
        print(
            f"[PASS] 5. 本地对齐初稿生成成功（id=#{tmp_id}，相似度 {local_data['diff']['stats']['similarity_pct']}%，真实性哨兵通过）"
        )

        try:
            # 6. 人工微调并测试新增数字哨兵
            updated_text = local_data["version"]["tailored_text"] + "\n- 测试项：虚构新增 888% 增长用于校验哨兵"
            r = client.put(
                f"/api/resume-versions/{tmp_id}",
                json={
                    "version_name": "测试临时版本",
                    "target_role": ctx["job"]["title"],
                    "target_company": ctx["job"]["company_name"],
                    "tailored_text": updated_text,
                    "status": "draft",
                    "note": "verify test",
                },
            )
            assert r.status_code == 200 and r.json()["ok"] is True
            upd = r.json()["data"]
            assert upd["truthfulness_audit"]["passed_basic_check"] is False
            assert "888%" in upd["truthfulness_audit"]["new_numbers_to_verify"]
            print("[PASS] 6. 编辑器更新与真实性哨兵（拦截新增 888%）生效")

            # 7. A4 HTML 预览（脱敏）
            raw_resume_text = ctx["base_resume"]["raw_text"]
            found_phones = re.findall(r"1[3-9]\d(?:[- ]?\d{4}){2}", raw_resume_text)
            found_emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_resume_text)
            first_line_name = (raw_resume_text.splitlines()[0].strip() if raw_resume_text.splitlines() else "")
            r = client.get(f"/api/resume-versions/{tmp_id}/preview-html?mask_pii=1")
            assert r.status_code == 200
            html_body = r.text
            for ph in found_phones:
                assert ph not in html_body, f"phone leaked in html: {ph}"
            for em in found_emails:
                assert em not in html_body, f"email leaked in html: {em}"
            if found_phones:
                assert "****" in html_body
            print("[PASS] 7. A4 HTML 脱敏预览正确遮蔽手机与邮箱")

            # 8. Word (.docx) 导出（脱敏）
            r = client.get(f"/api/resume-versions/{tmp_id}/export/docx?mask_pii=1")
            assert r.status_code == 200
            assert r.content[:2] == b"PK"
            doc = Document(io.BytesIO(r.content))
            full_docx_text = "\n".join(p.text for p in doc.paragraphs)
            for ph in found_phones:
                assert ph not in full_docx_text, f"phone leaked in docx: {ph}"
            if found_phones:
                assert "****" in full_docx_text
            if first_line_name:
                assert first_line_name in full_docx_text
            print(f"[PASS] 8. Word (.docx) 导出合法且可重读（{len(r.content)} bytes，已脱敏）")

            # 9. PDF 导出（无头 Chrome/Edge）
            r = client.get(f"/api/resume-versions/{tmp_id}/export/pdf?mask_pii=0")
            assert r.status_code == 200, f"PDF export failed: {r.status_code} {r.text[:200]}"
            assert r.content.startswith(b"%PDF-") and len(r.content) > 10000
            print(f"[PASS] 9. PDF 无头渲染导出合法（{len(r.content)} bytes）")

            # 10. Agent Ingest 接口
            r = client.post(
                "/api/agent/ingest/resume-version",
                json={
                    "base_resume_id": base_id,
                    "job_id": 22,
                    "version_name": "Agent 入库验证临时版",
                    "tailored_text": local_data["version"]["tailored_text"],
                    "source_engine": "agent",
                    "status": "draft",
                },
            )
            assert r.status_code == 200 and r.json()["ok"] is True
            tmp_agent_id = r.json()["data"]["id"]
            client.delete(f"/api/resume-versions/{tmp_agent_id}")
            print("[PASS] 10. POST /api/agent/ingest/resume-version 写入与删除正常")
        finally:
            dr = client.delete(f"/api/resume-versions/{tmp_id}")
            assert dr.status_code == 200
            print(f"[PASS] 清理临时测试版本 #{tmp_id}")

        # 11. 相近岗位动态发现
        r = client.get("/api/discovery/similar-jobs")
        assert r.status_code == 200 and r.json()["ok"] is True
        disc = r.json()["data"]
        assert len(disc["families"]) >= 3
        print(
            f"[PASS] 11. 相近岗位动态发现正常（锚定 {disc['seed_job_count']} 个高价值样本，推荐 {len(disc['families'])} 个岗位族）"
        )
        for fam in disc["families"][:3]:
            print(f"    - {fam['family_name']}（契合 {fam['match_score_hint']}）| 薪资：{fam['expected_salary_band']}")

    print("=== 全部 11 项 V2.0 验证通过 ===")


if __name__ == "__main__":
    main()
