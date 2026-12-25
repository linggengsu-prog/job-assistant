from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AppSettings  # noqa: E402


def main() -> None:
    init_db()
    client = TestClient(app)

    # 1. Default safe values check
    r_get = client.get("/api/auto-collect")
    assert r_get.status_code == 200 and r_get.json()["ok"], r_get.text
    st = r_get.json()["data"]
    assert st["enabled"] is False, f"must default to disabled! got {st['enabled']}"
    assert st["interval_min"] == 60
    assert st["per_run"] == 5
    assert st["daily_cap"] == 20
    assert len(st["effective_keywords"]) >= 1, st
    print(
        f"[PASS] GET /api/auto-collect defaults safe: enabled={st['enabled']} "
        f"interval={st['interval_min']}m per_run={st['per_run']} cap={st['daily_cap']} "
        f"kws_source={st['keywords_source']} next_kw={st['next_keyword']}"
    )

    # 2. Reject overly aggressive settings (422)
    r_bad1 = client.put(
        "/api/auto-collect",
        json={"enabled": True, "interval_min": 5, "per_run": 5, "daily_cap": 20, "keywords": [], "start_hour": 9, "end_hour": 21},
    )
    assert r_bad1.status_code == 422, f"expected 422 for interval_min=5, got {r_bad1.status_code}"
    r_bad2 = client.put(
        "/api/auto-collect",
        json={"enabled": True, "interval_min": 60, "per_run": 50, "daily_cap": 40, "keywords": [], "start_hour": 9, "end_hour": 21},
    )
    assert r_bad2.status_code == 422, f"expected 422 for per_run=50, got {r_bad2.status_code}"
    r_bad3 = client.put(
        "/api/auto-collect",
        json={"enabled": True, "interval_min": 60, "per_run": 5, "daily_cap": 20, "keywords": [], "start_hour": 20, "end_hour": 9},
    )
    assert r_bad3.status_code == 422, f"expected 422 for start>=end, got {r_bad3.status_code}"
    print("[PASS] PUT /api/auto-collect rejects aggressive/invalid parameters (422)")

    # 3. Verify risk lock strictly blocks run-now without modifying lock file
    lock_path = Path.home() / ".boss-agent" / "cdp_risk_lock.json"
    lock_before = lock_path.read_text(encoding="utf-8") if lock_path.is_file() else None
    if lock_path.is_file():
        r_run = client.post("/api/auto-collect/run-now")
        assert r_run.status_code == 200 and r_run.json()["ok"], r_run.text
        res = r_run.json()["data"]["result"]
        assert res["ran"] is False and res["reason"] == "risk_locked", res
        lock_after = lock_path.read_text(encoding="utf-8")
        assert lock_before == lock_after, "cdp_risk_lock.json was unexpectedly modified!"
        print(f"[PASS] POST /api/auto-collect/run-now skipped safely due to risk lock: {res['message']}")
    else:
        print("[SKIP] cdp_risk_lock.json not present; skipping risk-lock skip assertion")

    # 4. Save valid config & restore default disabled state
    try:
        r_put = client.put(
            "/api/auto-collect",
            json={
                "enabled": True,
                "interval_min": 90,
                "per_run": 4,
                "daily_cap": 16,
                "keywords": ["产品运营", "售前支持"],
                "start_hour": 10,
                "end_hour": 20,
            },
        )
        assert r_put.status_code == 200 and r_put.json()["ok"], r_put.text
        upd = r_put.json()["data"]
        assert upd["enabled"] is True and upd["interval_min"] == 90 and upd["next_run_at"] is not None
        assert upd["keywords"] == ["产品运营", "售前支持"]
        print(f"[PASS] PUT /api/auto-collect persisted config (next_run_at={upd['next_run_at']})")
    finally:
        with SessionLocal() as db:
            cfg = db.get(AppSettings, 1)
            if cfg is not None:
                cfg.auto_collect_enabled = False
                cfg.auto_collect_interval_min = 60
                cfg.auto_collect_per_run = 5
                cfg.auto_collect_daily_cap = 20
                cfg.auto_collect_keywords_json = "[]"
                cfg.auto_collect_start_hour = 9
                cfg.auto_collect_end_hour = 21
                cfg.auto_collect_last_status = "默认暂停（等待用户确认开启）"
                db.commit()
        print("[PASS] Restored safe default auto_collect state (enabled=False)")


if __name__ == "__main__":
    main()
