from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AppSettings  # noqa: E402
from app.services.auto_collector import assess_collect_risk  # noqa: E402


def main() -> None:
    init_db()

    # 1. Pure unit test for assess_collect_risk (green / yellow / red / risk_lock)
    cfg_green = SimpleNamespace(
        auto_collect_enabled=True,
        auto_collect_interval_min=120,
        auto_collect_per_run=5,
        auto_collect_daily_cap=15,
        auto_collect_start_hour=9,
        auto_collect_end_hour=21,
    )
    r_g = assess_collect_risk(cfg_green, False)
    assert r_g["level"] == "green", r_g

    cfg_yellow = SimpleNamespace(
        auto_collect_enabled=True,
        auto_collect_interval_min=60,
        auto_collect_per_run=5,
        auto_collect_daily_cap=20,
        auto_collect_start_hour=9,
        auto_collect_end_hour=21,
    )
    r_y = assess_collect_risk(cfg_yellow, False)
    assert r_y["level"] == "yellow", r_y

    cfg_red = SimpleNamespace(
        auto_collect_enabled=True,
        auto_collect_interval_min=30,
        auto_collect_per_run=10,
        auto_collect_daily_cap=40,
        auto_collect_start_hour=7,
        auto_collect_end_hour=23,
    )
    r_r = assess_collect_risk(cfg_red, False)
    assert r_r["level"] == "red", r_r

    r_lock = assess_collect_risk(cfg_green, True)
    assert r_lock["level"] == "red", r_lock
    print(
        f"[PASS] assess_collect_risk unit check: green={r_g['score']}, "
        f"yellow={r_y['score']}, red={r_r['score']}, locked={r_lock['score']}"
    )

    client = TestClient(app)

    # 2. GET /api/auto-collect exposes risk_assessment
    r_ac = client.get("/api/auto-collect")
    assert r_ac.status_code == 200 and r_ac.json()["ok"]
    ra = r_ac.json()["data"].get("risk_assessment")
    assert isinstance(ra, dict) and ra["level"] in ("green", "yellow", "red"), ra
    print(f"[PASS] GET /api/auto-collect risk_assessment={ra['level']} ({ra['label']})")

    # 3. GET / PUT / idempotent check-catchup for /api/daily-recommend
    r_dr = client.get("/api/daily-recommend")
    assert r_dr.status_code == 200 and r_dr.json()["ok"], r_dr.text
    dr = r_dr.json()["data"]
    assert "enabled" in dr and "ran_today" in dr and "today_jobs" in dr, dr
    orig_enabled = dr["enabled"]
    orig_last_date = dr["last_date"]

    try:
        r_put = client.put("/api/daily-recommend", json={"enabled": False})
        assert r_put.status_code == 200 and r_put.json()["data"]["enabled"] is False
        r_put2 = client.put("/api/daily-recommend", json={"enabled": True})
        assert r_put2.status_code == 200 and r_put2.json()["data"]["enabled"] is True

        # Mark today as already run -> check-catchup MUST skip with zero BOSS requests
        today = datetime.now().strftime("%Y-%m-%d")
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            cfg.daily_recommend_last_date = today
            db.commit()
        r_catch = client.post("/api/daily-recommend/check-catchup")
        assert r_catch.status_code == 200 and r_catch.json()["ok"]
        res = r_catch.json()["data"]["result"]
        assert res["ran"] is False and res["reason"] == "already_ran_today", res
        print("[PASS] POST /api/daily-recommend/check-catchup idempotent skip (already_ran_today)")
    finally:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            if cfg is not None:
                cfg.daily_recommend_enabled = orig_enabled
                cfg.daily_recommend_last_date = orig_last_date
                db.commit()

    # 4. Verify 14/14 qualified jobs for Persona #1 are zero-shell (incl. #35 深圳智言提示词)
    r_q = client.get("/api/jobs?screen_status=qualified&page_size=50")
    assert r_q.status_code == 200 and r_q.json()["ok"]
    q_jobs = r_q.json()["data"]
    assert len(q_jobs) == 14, f"expected 14 qualified jobs, got {len(q_jobs)}"
    missing_a = [j["id"] for j in q_jobs if j["latest_analysis"] is None]
    missing_i = [j["id"] for j in q_jobs if j["company"]["intel_status"] != "completed"]
    assert not missing_a and not missing_i, f"incomplete qualified jobs: a={missing_a} i={missing_i}"
    j35 = next(j for j in q_jobs if j["id"] == 35)
    assert j35["company"]["intel_verdict_light"] == "yellow"
    assert j35["district"] == "宝安区"
    print(
        f"[PASS] 14/14 qualified jobs zero-shell! #35 {j35['company']['name']} "
        f"light={j35['company']['intel_verdict_light']} score={j35['latest_analysis']['total_score']} "
        f"level={j35['latest_analysis']['recommend_level']}"
    )


if __name__ == "__main__":
    main()
