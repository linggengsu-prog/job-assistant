from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def main() -> None:
    client = TestClient(app)

    # 1. Frontend production build exists
    dist_index = ROOT_DIR / "frontend" / "dist" / "index.html"
    dist_js = list((ROOT_DIR / "frontend" / "dist" / "assets").glob("*.js"))
    assert dist_index.is_file(), "missing frontend/dist/index.html"
    assert len(dist_js) >= 1, "missing frontend/dist/assets/*.js"
    print(f"[PASS] frontend/dist ready ({dist_js[0].name})")

    # 2. Health check (WAL + 32 real jobs)
    r_h = client.get("/api/health")
    assert r_h.status_code == 200 and r_h.json()["ok"], r_h.text
    h = r_h.json()["data"]
    assert h["sqlite_journal_mode"] == "wal", h
    assert h["counts"]["jobs"] == 32, h
    print(f"[PASS] GET /api/health wal={h['sqlite_journal_mode']} jobs={h['counts']['jobs']} ai_mode={h['ai_mode']}")

    # 3. Settings security check (no plaintext api_key_stored leaked)
    r_set = client.get("/api/settings")
    assert r_set.status_code == 200 and r_set.json()["ok"]
    sdata = r_set.json()["data"]
    assert "api_key_stored" not in sdata, "plaintext api_key_stored leaked!"
    assert "prefer_cdp_browser" in sdata and "cdp_url" in sdata
    print("[PASS] GET /api/settings clean (masked key + CDP settings)")

    # 4. Boss status read-only check & risk lock file untouched
    lock_path = Path.home() / ".boss-agent" / "cdp_risk_lock.json"
    lock_before = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    r_bs = client.get("/api/boss/status?live=false")
    assert r_bs.status_code == 200 and r_bs.json()["ok"]
    bs = r_bs.json()["data"]
    assert "risk_lock" in bs and "cdp_available" in bs
    lock_after = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    assert lock_before == lock_after, "cdp_risk_lock.json modified!"
    print(f"[PASS] GET /api/boss/status connected={bs['connected']} risk_locked={bs['risk_lock']['risk_locked']} cdp={bs['cdp_available']}")

    # 5. Personas check (7 workspace fields)
    r_p = client.get("/api/personas")
    assert r_p.status_code == 200 and r_p.json()["ok"]
    personas = r_p.json()["data"]
    assert len(personas) >= 1
    p1 = next((p for p in personas if p["id"] == 1), None)
    assert p1 is not None and p1["is_active"] is True
    for field in (
        "target_city",
        "salary_min",
        "salary_max",
        "experience_tier",
        "graduation_year",
        "major_category",
        "custom_red_flags",
    ):
        assert field in p1, f"missing {field} in persona"
    print(f"[PASS] GET /api/personas active=#1 {p1['name']} ({p1['salary_min']}-{p1['salary_max']})")

    # 6. Overview analytics check
    r_ov = client.get("/api/overview")
    assert r_ov.status_code == 200 and r_ov.json()["ok"]
    ov = r_ov.json()["data"]
    assert ov["total_jobs"] == 32 and ov["qualified_jobs"] == 13 and ov["filtered_jobs"] == 19
    a = ov["analytics"]
    assert len(a["funnel"]) == 5
    assert len(a["quadrant_points"]) == 13
    assert a["verdict_distribution"]["green"] == 6 and a["verdict_distribution"]["yellow"] == 7
    print("[PASS] GET /api/overview 32->13->13->9->6 verified")

    # 7. Qualified jobs completeness (13/13 analysis + company intel)
    r_q = client.get("/api/jobs?screen_status=qualified&page_size=50")
    assert r_q.status_code == 200 and r_q.json()["ok"]
    q_jobs = r_q.json()["data"]
    assert len(q_jobs) == 13
    assert all(j["latest_analysis"] is not None for j in q_jobs)
    assert all(j["company"]["intel_status"] == "completed" for j in q_jobs)
    print("[PASS] GET /api/jobs qualified 13/13 zero-shell verified")

    # 8. JSON & CSV (UTF-8 BOM) export
    r_json = client.get("/api/export?format=json")
    assert r_json.status_code == 200
    exp = json.loads(r_json.content.decode("utf-8"))
    assert exp["count"] == 32 and len(exp["items"]) == 32
    r_csv = client.get("/api/export?format=csv")
    assert r_csv.status_code == 200
    assert r_csv.content.startswith(b"\xef\xbb\xbf"), "CSV export missing UTF-8 BOM!"
    print(f"[PASS] GET /api/export json(count={exp['count']}) & csv(UTF-8 BOM, {len(r_csv.content)} bytes)")

    # 9. Hot backup snapshot creation & verification
    r_bk = client.post("/api/backup")
    assert r_bk.status_code == 200 and r_bk.json()["ok"], r_bk.text
    bk = r_bk.json()["data"]
    assert bk["size_bytes"] > 0
    r_bks = client.get("/api/backups")
    assert r_bks.status_code == 200 and any(x["filename"] == bk["filename"] for x in r_bks.json()["data"])
    print(f"[PASS] POST /api/backup created {bk['filename']} ({bk['size_bytes']} bytes)")

    # 10. Delivery docs exist
    for doc in ("README.md", "USER_GUIDE.md", "PROJECT_PROMPT.md", "TECHNICAL_PLAN.md", "PROJECT_STATUS.md"):
        assert (ROOT_DIR / doc).is_file(), f"missing {doc}"
    print("[PASS] All 5 core docs present")
    print("\n=== V1.0 RELEASE ACCEPTANCE: ALL CHECKS PASSED ===")


if __name__ == "__main__":
    main()
