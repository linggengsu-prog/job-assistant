from __future__ import annotations

import base64
import io
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
os.chdir(str(ROOT))

from docx import Document  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.adapters.boss_cli import BossCliResult  # noqa: E402
from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402

# 1x1 合法透明 PNG 图片字节（验证嵌入头像/图标 100% 保留）
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _build_rich_docx_bytes() -> bytes:
    doc = Document()

    # 1. 嵌入图片（模拟证件照）
    p_pic = doc.add_paragraph()
    r_pic = p_pic.add_run()
    r_pic.add_picture(io.BytesIO(_TINY_PNG), width=Inches(0.6))

    # 2. 锁定姓名
    p_name = doc.add_paragraph()
    r_n = p_name.add_run("张测试")
    r_n.bold = True
    r_n.font.size = Pt(16)
    r_n.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    # 3. 可编辑副标题（定位）
    p_sub = doc.add_paragraph()
    r_s = p_sub.add_run("方案策划工程师 ｜ 产品资料体系 · AI 工作流落地")
    r_s.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)

    # 4. 锁定联系方式
    doc.add_paragraph("138-0013-8000 | test_user@example.com | 现居深圳")

    # 5. 锁定章节标题
    doc.add_paragraph("【工作经历】")

    # 6. 锁定公司+时间
    doc.add_paragraph("深圳测试科技有限公司 ｜方案策划工程师 2025.01 – 至今")

    # 7. 双段式 Run（粗体前导词 + 常规正文）
    p_b = doc.add_paragraph()
    r_lead = p_b.add_run("推广手册编写：")
    r_lead.bold = True
    r_body = p_b.add_run("独立负责 5 类产品推广手册与客户方案讲解。")
    r_body.bold = False

    # 8. 表格内容
    tbl = doc.add_table(rows=1, cols=2)
    tbl.cell(0, 0).paragraphs[0].text = "关键成果"
    tbl.cell(0, 1).paragraphs[0].text = "数据闭环：把报表回收率从 10% 提升至 95%。"

    # 9. 锁定教育背景
    doc.add_paragraph("XX大学 ｜网络与新媒体（本科） 2021.09 – 2025.06")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def main() -> None:
    print("=== V2.1 原位保真改写 + 人工确认投递队列验证 ===")
    orig_bytes = _build_rich_docx_bytes()
    created_resume_id: int | None = None
    created_version_id: int | None = None
    created_delivery_id: int | None = None
    created_files: list[Path] = []

    with TestClient(app) as client:
        try:
            # 1. 上传带图片和表格的 Word 原件
            r = client.post(
                "/api/resumes/upload",
                files={
                    "file": (
                        "测试通用简历_原件.docx",
                        orig_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
                data={"name": "V2.1原件测试简历", "is_primary": "false"},
            )
            assert r.status_code == 200 and r.json()["ok"] is True, r.text
            res_data = r.json()["data"]
            created_resume_id = res_data["id"]
            assert res_data["has_original_file"] is True
            assert res_data["original_file_ext"] == "docx"
            assert res_data["locked_slots_count"] >= 4
            assert res_data["editable_slots_count"] >= 2
            slots = res_data["docx_slots"]
            print(
                f"[PASS] 1. Word 原件存档与槽位锁定（id=#{created_resume_id}，可改 {res_data['editable_slots_count']} / 锁定 {res_data['locked_slots_count']}）"
            )

            # 记录原件磁盘路径用于清理
            from app.db import SessionLocal
            from app.models import Resume

            with SessionLocal() as db:
                row = db.get(Resume, created_resume_id)
                if row and row.original_file_path:
                    created_files.append(settings.data_path / row.original_file_path)

            # 2. 找到可编辑槽位与锁定槽位（尝试同时篡改锁定槽位以验证保护锁）
            sub_slot = next(s for s in slots if "方案策划工程师" in s["text"] and not s["locked"])
            bullet_slot = next(s for s in slots if "推广手册编写" in s["text"])
            contact_slot = next(s for s in slots if "138-0013-8000" in s["text"])
            assert contact_slot["locked"] is True

            # 3. 创建带 docx_patches 的定制版（含 1 条恶意改写锁定联系方式的补丁测试拦截）
            r = client.post(
                "/api/resume-versions",
                json={
                    "base_resume_id": created_resume_id,
                    "job_id": 22,
                    "version_name": "V2.1原位保真测试版",
                    "target_company": "星云智能科技",
                    "target_role": "AI 大模型解决方案售前工程师",
                    "tailored_text": res_data["raw_text"].replace(
                        "推广手册编写：独立负责 5 类产品推广手册与客户方案讲解。",
                        "方案转译与售前演示：独立主导 5 类产品方案讲解与客户演示。",
                    ),
                    "docx_patches": [
                        {
                            "slot_id": sub_slot["slot_id"],
                            "original_text": sub_slot["text"],
                            "new_text": "意向岗位：AI 大模型解决方案售前工程师 ｜ 方案转译 · AI 工作流落地",
                            "reason": "前置目标岗位",
                        },
                        {
                            "slot_id": bullet_slot["slot_id"],
                            "original_text": bullet_slot["text"],
                            "new_text": "方案转译与售前演示：独立主导 5 类产品方案讲解与客户演示。",
                            "reason": "保留粗体前导词样式替换",
                        },
                        {
                            "slot_id": contact_slot["slot_id"],
                            "original_text": contact_slot["text"],
                            "new_text": "TAMPERED_CONTACT",
                            "reason": "测试锁定槽位拦截",
                        },
                    ],
                    "preserve_original_layout": True,
                    "source_engine": "manual",
                    "status": "draft",
                },
            )
            assert r.status_code == 200 and r.json()["ok"] is True, r.text
            ver_data = r.json()["data"]
            created_version_id = ver_data["id"]
            assert ver_data["preserve_original_layout"] is True
            print(f"[PASS] 2. 创建原位补丁定制版成功（id=#{created_version_id}）")

            # 4. 导出原位保真 .docx（未脱敏）
            r = client.get(f"/api/resume-versions/{created_version_id}/export/docx?mask_pii=0")
            assert r.status_code == 200
            assert r.headers.get("x-layout-mode") == "original-docx-inplace"
            out_doc = Document(io.BytesIO(r.content))
            out_texts = "\n".join(p.text for p in out_doc.paragraphs)
            assert "意向岗位：AI 大模型解决方案售前工程师" in out_texts
            assert "方案转译与售前演示：" in out_texts
            assert "TAMPERED_CONTACT" not in out_texts and "138-0013-8000" in out_texts
            assert len(out_doc.inline_shapes) == 1, "embedded image lost!"
            assert len(out_doc.tables) == 1 and "95%" in out_doc.tables[0].cell(0, 1).text
            # 检查双段式粗体保留
            bullet_p = next(p for p in out_doc.paragraphs if "方案转译与售前演示" in p.text)
            assert bullet_p.runs[0].bold is True and bullet_p.runs[1].bold is False
            print("[PASS] 3. Word 原位保真校验通过（图片/表格/粗体前导词/锁定联系方式 100% 保留）")

            # 5. 导出脱敏版原位 .docx
            r_mask = client.get(f"/api/resume-versions/{created_version_id}/export/docx?mask_pii=1")
            assert r_mask.status_code == 200
            mask_doc = Document(io.BytesIO(r_mask.content))
            mask_txt = "\n".join(p.text for p in mask_doc.paragraphs)
            assert "138-0013-8000" not in mask_txt and "138-****-8000" in mask_txt
            assert "***@***.com" in mask_txt
            assert len(mask_doc.inline_shapes) == 1
            print("[PASS] 4. 原位 .docx 脱敏版校验通过（保留图片，遮蔽手机与邮箱）")

            # 6. 验证 WPS COM 原样转 PDF
            r_pdf = client.get(f"/api/resume-versions/{created_version_id}/export/pdf?mask_pii=0")
            assert r_pdf.status_code == 200
            pdf_mode = r_pdf.headers.get("x-layout-mode")
            assert r_pdf.content.startswith(b"%PDF-") and len(r_pdf.content) > 5000
            print(f"[PASS] 5. 原件 PDF 导出成功（mode={pdf_mode}, size={len(r_pdf.content)} bytes）")

            # 7. 加入待确认投递队列（物化 .docx + .pdf 附件 + 生成话术）
            r_prep = client.post(
                "/api/deliveries/prepare",
                json={"job_id": 22, "resume_version_id": created_version_id},
            )
            assert r_prep.status_code == 200 and r_prep.json()["ok"] is True, r_prep.text
            deliv = r_prep.json()["data"]["delivery"]
            created_delivery_id = deliv["id"]
            assert deliv["status"] == "pending_confirm"
            assert deliv["has_docx_file"] is True and deliv["has_pdf_file"] is True
            assert len(deliv["greeting_message"]) >= 20
            created_files.append(settings.data_path / deliv["attachment_docx_path"])
            created_files.append(settings.data_path / deliv["attachment_pdf_path"])
            print(
                f"[PASS] 6. 加入待确认投递队列成功（id=#{created_delivery_id}，附件双落盘，mode={r_prep.json()['data']['layout_mode']}）"
            )

            # 8. 风控锁拦截测试（Mock read_risk_lock_state）
            with patch(
                "app.routers.deliveries.read_risk_lock_state",
                return_value={"risk_locked": True, "reason": "MOCK_LOCK"},
            ):
                r_lock = client.post(
                    f"/api/deliveries/{created_delivery_id}/confirm-send", json={}
                )
                assert r_lock.status_code == 423, f"expected 423, got {r_lock.status_code}"
            print("[PASS] 7. 风控锁拦截闸门生效（HTTP 423 RISK_LOCKED）")

            # 9. 人工确认发送测试（Mock boss_adapter.greet，绝不向真实 HR 发送！）
            mock_greet = AsyncMock(
                return_value=BossCliResult(ok=True, command="greet", data={"mock": True})
            )
            with (
                patch(
                    "app.routers.deliveries.read_risk_lock_state",
                    return_value={"risk_locked": False},
                ),
                patch("app.routers.deliveries.boss_adapter.greet", mock_greet),
            ):
                r_send = client.post(
                    f"/api/deliveries/{created_delivery_id}/confirm-send",
                    json={"greeting_message": "测试审定后的打招呼话术（MOCK）"},
                )
                assert r_send.status_code == 200 and r_send.json()["data"]["sent"] is True
                assert r_send.json()["data"]["delivery"]["status"] == "greeted"
                assert mock_greet.called is True
                print("[PASS] 8. 人工确认投递成功推进为 greeted（已 Mock 隔离，未向真实 HR 发信）")

                # 10. 防重复投递幂等拦截
                r_dup = client.post(
                    f"/api/deliveries/{created_delivery_id}/confirm-send",
                    json={"greeting_message": "重复发送测试"},
                )
                assert r_dup.status_code == 409, f"expected 409, got {r_dup.status_code}"
                print("[PASS] 9. 防重复投递幂等拦截生效（HTTP 409 ALREADY_DELIVERED）")
        finally:
            if created_delivery_id is not None:
                client.delete(f"/api/deliveries/{created_delivery_id}")
            if created_version_id is not None:
                client.delete(f"/api/resume-versions/{created_version_id}")
            if created_resume_id is not None:
                client.delete(f"/api/resumes/{created_resume_id}")
            for fp in created_files:
                if fp.is_file():
                    fp.unlink(missing_ok=True)
            print("[PASS] 清理全部临时测试记录与测试附件完成")

    print("=== 全部 V2.1 验证项通过 ===")


if __name__ == "__main__":
    main()
