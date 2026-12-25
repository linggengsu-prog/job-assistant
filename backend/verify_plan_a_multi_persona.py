from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CapabilityPersona, JobPersonaState  # noqa: E402


def main() -> None:
    init_db()
    client = TestClient(app)

    # 1. Verify primary persona #1 zero data loss after migration + backfill
    r_p1_ov = client.get("/api/overview")
    assert r_p1_ov.status_code == 200 and r_p1_ov.json()["ok"], r_p1_ov.text
    ov1 = r_p1_ov.json()["data"]
    assert ov1["active_persona"]["id"] == 1, f"expected persona 1 active, got {ov1['active_persona']}"
    assert ov1["total_jobs"] == 32, ov1["total_jobs"]
    assert ov1["qualified_jobs"] == 13, ov1["qualified_jobs"]
    assert ov1["filtered_jobs"] == 19, ov1["filtered_jobs"]
    assert ov1["qualified_green_light"] == 6, ov1["qualified_green_light"]
    assert len(ov1["analytics"]["quadrant_points"]) == 13
    p1_fav_before = ov1["favorite_jobs"]
    print(
        f"[PASS] Persona #1 intact: total={ov1['total_jobs']} qualified={ov1['qualified_jobs']} "
        f"filtered={ov1['filtered_jobs']} scatter={len(ov1['analytics']['quadrant_points'])} "
        f"salary={ov1['profile_summary']['salary_min']}-{ov1['profile_summary']['salary_max']}"
    )

    # 2. Create temporary Persona #2 (资深 AI / 硬件解决方案专家, 18K-30K, mid, tech)
    temp_pid = None
    try:
        r_create = client.post(
            "/api/personas",
            json={
                "name": "【验证临时】资深 AI/硬件方案专家",
                "positioning_summary": "用于验证多简历工作空间隔离",
                "target_city": "深圳",
                "salary_min": 18000,
                "salary_max": 30000,
                "experience_tier": "mid",
                "graduation_year": "",
                "major_category": "tech",
                "custom_red_flags": [],
                "source_engine": "manual",
                "activate": True,
            },
        )
        assert r_create.status_code == 200 and r_create.json()["ok"], r_create.text
        temp_pid = r_create.json()["data"]["id"]
        print(f"[PASS] Created & activated temp Persona #{temp_pid}")

        # 3. Verify Overview switches completely to Persona #2
        r_p2_ov = client.get("/api/overview")
        assert r_p2_ov.status_code == 200 and r_p2_ov.json()["ok"]
        ov2 = r_p2_ov.json()["data"]
        assert ov2["active_persona"]["id"] == temp_pid
        assert ov2["profile_summary"]["salary_min"] == 18000
        assert ov2["profile_summary"]["salary_max"] == 30000
        assert len(ov2["analytics"]["quadrant_points"]) == 0, (
            f"Persona #2 MUST NOT see Persona #1 scores! got {len(ov2['analytics']['quadrant_points'])}"
        )
        assert ov2["qualified_jobs"] != ov1["qualified_jobs"], (
            f"Expected different screening count for mid/18-30K vs entry/8-12K! both={ov2['qualified_jobs']}"
        )
        print(
            f"[PASS] Persona #2 isolated overview: qualified={ov2['qualified_jobs']} "
            f"(vs P1={ov1['qualified_jobs']}), scatter=0 (no leakage!), salary=18000-30000"
        )

        # 4. Verify job list returns null latest_analysis for Persona #2
        r_p2_jobs = client.get("/api/jobs?screen_status=qualified&page_size=50")
        assert r_p2_jobs.status_code == 200 and r_p2_jobs.json()["ok"]
        assert all(j["latest_analysis"] is None for j in r_p2_jobs.json()["data"])
        print("[PASS] Persona #2 job list has 0 leaked Persona #1 analyses")

        # 5. Favorite a job under Persona #2 and verify Persona #1 is unaffected
        r_act = client.post(
            "/api/jobs/22/action",
            json={"status": "favorite", "note": "仅第二画像收藏"},
        )
        assert r_act.status_code == 200 and r_act.json()["ok"]
        r_p2_j22 = client.get("/api/jobs/22")
        assert r_p2_j22.json()["data"]["action_status"] == "favorite"

        # 6. Switch back to Persona #1 & verify isolation
        r_back = client.post("/api/personas/1/activate")
        assert r_back.status_code == 200 and r_back.json()["ok"]
        r_p1_ov2 = client.get("/api/overview")
        ov1_after = r_p1_ov2.json()["data"]
        assert ov1_after["favorite_jobs"] == p1_fav_before, (
            f"Persona #1 favorites polluted! before={p1_fav_before} after={ov1_after['favorite_jobs']}"
        )
        assert len(ov1_after["analytics"]["quadrant_points"]) == 13
        print(
            f"[PASS] Switched back to Persona #1: favorites={ov1_after['favorite_jobs']} (unchanged!), "
            f"scatter={len(ov1_after['analytics']['quadrant_points'])}"
        )

        # 7. Test PUT /api/personas/{temp_pid} dynamic rescreen
        r_upd = client.put(
            f"/api/personas/{temp_pid}",
            json={
                "name": "【验证临时】资深专家-改红线",
                "target_city": "深圳",
                "salary_min": 18000,
                "salary_max": 30000,
                "experience_tier": "mid",
                "graduation_year": "",
                "major_category": "tech",
                "custom_red_flags": ["解决方案"],
            },
        )
        assert r_upd.status_code == 200 and r_upd.json()["ok"], r_upd.text
        c_after = r_upd.json()["data"]["rescreen_counts"]
        print(
            f"[PASS] PUT /api/personas/{temp_pid} custom_red_flags rescreened: "
            f"qualified={c_after['qualified']} filtered={c_after['filtered']}"
        )
    finally:
        with SessionLocal() as db:
            if temp_pid is not None:
                tp = db.get(CapabilityPersona, temp_pid)
                if tp is not None:
                    db.delete(tp)
            p1 = db.get(CapabilityPersona, 1)
            if p1 is not None:
                p1.is_active = True
            db.commit()
        print("[PASS] Cleaned up temp Persona & ensured Persona #1 active")

    # 8. Final sanity count
    with SessionLocal() as db:
        st_count = db.query(JobPersonaState).filter(JobPersonaState.persona_id == 1).count()
        assert st_count == 32, f"expected 32 states for persona #1, got {st_count}"
        print(f"[PASS] Final DB check: {st_count} JobPersonaState rows for Persona #1")


if __name__ == "__main__":
    main()
