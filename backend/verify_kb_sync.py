from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.kb_sync import KB_ROOT, classify_gap_category  # noqa: E402


def main() -> None:
    init_db()

    # 1. Category routing unit test
    assert classify_gap_category("底层大模型部署/RAG 架构") == "01-AI与Agent开发"
    assert classify_gap_category("Axure 原型与 SQL 数据分析") == "04-办公剪辑与电脑数码"
    assert classify_gap_category("跨境电商亚马逊 ERP 与 SaaS 认知") == "06-行业新闻与认知商业"
    assert classify_gap_category("面试表达与 HR 反问排雷") == "03-求职面试与职场成长"
    print("[PASS] classify_gap_category routing check (01/04/06/03)")

    # 2. Check existing KB files preserved
    index_path = KB_ROOT / "INDEX.md"
    assert index_path.is_file(), f"missing {index_path}"
    before_index = index_path.read_text(encoding="utf-8")
    assert "大佬眼中的Agent开发" in before_index
    assert "抖音收藏夹自动化与风控踩坑" in before_index
    assert "AI应用与Agent工程化闭环" in before_index

    client = TestClient(app)

    # 3. Sync Top 1 best green-light job (#22 示例公司 B) to KB
    r1 = client.post("/api/daily-recommend/sync-kb", json={"job_id": 22})
    assert r1.status_code == 200 and r1.json()["ok"], r1.text
    sr1 = r1.json()["data"]["sync_result"]
    assert sr1["synced"] is True and sr1["job_id"] == 22, sr1
    assert len(sr1["cards_written"]) >= 2, sr1
    for cw in sr1["cards_written"]:
        p = Path(cw["path"])
        assert p.is_file(), f"card not written: {p}"
        txt = p.read_text(encoding="utf-8")
        assert txt.startswith("---\n"), f"missing YAML frontmatter: {p}"
        assert "## 一句话核心结论" in txt and "## 精华要点拆解" in txt, p
        assert "### 推荐学习方法" in txt, p
    print(
        f"[PASS] Synced #{sr1['job_id']} {sr1['company_name']} -> "
        + ", ".join(f"{w['category']}/{w['filename']}" for w in sr1["cards_written"])
    )

    # 4. Verify INDEX.md keeps old cards/chain AND reflects new cards
    after_index = index_path.read_text(encoding="utf-8")
    assert "大佬眼中的Agent开发" in after_index
    assert "抖音收藏夹自动化与风控踩坑" in after_index
    assert "AI应用与Agent工程化闭环" in after_index
    for cw in sr1["cards_written"]:
        assert cw["filename"] in after_index, f"INDEX missing {cw['filename']}"
    print("[PASS] kb/INDEX.md preserved history & updated counts/links")

    # 5. Idempotency check (re-running MUST NOT duplicate index rows)
    r2 = client.post("/api/daily-recommend/sync-kb", json={"job_id": 22})
    assert r2.status_code == 200 and r2.json()["ok"]
    after_index_2 = index_path.read_text(encoding="utf-8")
    for cw in sr1["cards_written"]:
        cnt = after_index_2.count(cw["filename"])
        assert cnt == 1, f"duplicate index entry ({cnt}) for {cw['filename']}"
    print("[PASS] Idempotent re-sync verified (no duplicate rows)")

    # 6. Check GET /api/daily-recommend exposes kb fields
    r_dr = client.get("/api/daily-recommend")
    assert r_dr.status_code == 200 and r_dr.json()["ok"]
    dr = r_dr.json()["data"]
    assert dr["kb_available"] is True and dr["last_kb_sync_summary"], dr
    print(f"[PASS] GET /api/daily-recommend kb_available={dr['kb_available']} summary={dr['last_kb_sync_summary']}")


if __name__ == "__main__":
    main()
