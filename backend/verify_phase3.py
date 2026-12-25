from __future__ import annotations

import json
import sys
import time

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.adapters.boss_cli import is_blocking_error
from app.db import Base, SessionLocal
from app.main import app
from app.models import SearchTask
from app.services.job_ingest import (
    compute_content_hash,
    merge_detail_into_job,
    parse_salary_range,
    upsert_job_from_dict,
)


def test_pure_unit_logic() -> None:
    # 1. Salary parser
    assert parse_salary_range("8-12K·13薪") == (8000, 12000)
    assert parse_salary_range("10-15k") == (10000, 15000)
    assert parse_salary_range("8000-12000元/月") == (8000, 12000)
    assert parse_salary_range("面议") == (None, None)
    assert parse_salary_range("200-300元/天") == (None, None)
    print("UNIT_SALARY_PARSE: OK")

    # 2. Blocking error detector
    assert is_blocking_error("AUTH_REQUIRED") is True
    assert is_blocking_error("RISK_CONTROL") is True
    assert is_blocking_error("CAPTCHA_REQUIRED") is True
    assert is_blocking_error("RATE_LIMITED") is True
    assert is_blocking_error("CLI_INVALID_JSON") is False
    print("UNIT_BLOCKING_DETECTOR: OK")

    # 3. In-memory DB dedup & detail merge (never pollutes real data/job_assistant.db)
    mem_engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=mem_engine)
    MemSession = sessionmaker(bind=mem_engine, future=True)
    with MemSession() as db:
        raw_1 = {
            "encrypt_job_id": "enc_001",
            "security_id": "sec_001",
            "job_name": "项目运营专员",
            "brand_name": "深圳示例科技有限公司",
            "salary_desc": "9-12K·13薪",
            "city_name": "深圳",
            "area_district": "南山区",
            "job_experience": "1-3年",
            "job_degree": "本科",
            "brand_scale_name": "100-499人",
            "brand_industry": "智能硬件",
            "welfare_list": ["双休", "五险一金"],
            "job_desc": "负责项目推进与跨部门协调",
        }
        job1, is_new1 = upsert_job_from_dict(db, raw_1)
        db.commit()
        assert is_new1 is True
        h1 = job1.content_hash
        assert h1 == compute_content_hash(
            "项目运营专员", "9-12K·13薪", "负责项目推进与跨部门协调", ["双休", "五险一金"]
        )

        # Duplicate with empty jd_text must NOT overwrite existing jd_text
        raw_dup = {
            "encrypt_job_id": "enc_001",
            "security_id": "sec_001_new",
            "job_name": "项目运营专员",
            "brand_name": "深圳示例科技有限公司",
            "salary_desc": "9-12K·13薪",
            "city_name": "深圳",
            "job_desc": "",
        }
        job2, is_new2 = upsert_job_from_dict(db, raw_dup)
        db.commit()
        assert is_new2 is False
        assert job2.id == job1.id
        assert job2.security_id == "sec_001_new"
        assert job2.jd_text == "负责项目推进与跨部门协调"

        # Merge detail refreshes JD and content_hash
        merge_detail_into_job(
            db,
            job2,
            {
                "job_desc": "负责项目推进、跨部门协调及方案策划，双休不经常出差",
                "boss_name": "林女士",
                "boss_title": "项目总监",
                "active_status": "今日活跃",
            },
        )
        db.commit()
        assert job2.content_hash != h1
        assert job2.hr_name == "林女士"
        assert job2.hr_active_status == "今日活跃"

        count = db.execute(text("SELECT COUNT(*) FROM jobs")).scalar()
        assert count == 1
    print("UNIT_DEDUP_AND_MERGE: OK")


def test_live_adapter_and_sse() -> None:
    created_task_id: int | None = None
    with TestClient(app) as client:
        # 1. Real boss status check (local, zero network)
        r = client.get("/api/boss/status?live=false")
        assert r.status_code == 200, r.text
        st = r.json()["data"]
        print(
            "BOSS_STATUS:",
            json.dumps(
                {
                    "connected": st["connected"],
                    "auth_state": st["auth_state"],
                    "error_code": st["error_code"],
                    "has_recovery": bool(st["recovery_action"]),
                },
                ensure_ascii=False,
            ),
        )
        assert st["connected"] is False
        assert st["error_code"] == "AUTH_REQUIRED"
        assert st["recovery_action"] and "login" in st["recovery_action"]

        # 2. Trigger search task while unauthenticated -> preflight stops cleanly & SSE replays events
        sr = client.post(
            "/api/jobs/search",
            json={
                "keywords": ["项目管理"],
                "city": "深圳",
                "salary": "8-12K",
                "max_pages": 1,
                "fetch_details": False,
            },
        )
        assert sr.status_code == 200, sr.text
        created_task_id = sr.json()["data"]["id"]

        # Wait briefly for async preflight to hit boss status (local ~1-2s)
        sse_lines: list[str] = []
        with client.stream("GET", f"/api/tasks/{created_task_id}/stream") as resp:
            assert resp.status_code == 200
            for line in resp.iter_lines():
                if line:
                    sse_lines.append(line)
                if "event: task_done" in sse_lines and line.startswith("data:"):
                    break

        joined = "\n".join(sse_lines)
        print("SSE_STREAM_EVENTS_COUNT:", sum(1 for l in sse_lines if l.startswith("event:")))
        assert "AUTH_REQUIRED" in joined
        assert "event: task_done" in joined

        # Verify task detail persisted cleanly
        td = client.get(f"/api/tasks/{created_task_id}").json()["data"]
        assert td["status"] == "failed"
        assert td["error_code"] == "AUTH_REQUIRED"
        assert len(td["events"]) >= 2

        # Verify control on finished task returns 409
        cr = client.post(
            f"/api/tasks/{created_task_id}/control", json={"action": "cancel"}
        )
        assert cr.status_code == 409
        print("TASK_PREFLIGHT_AND_SSE: OK")

    # Clean up smoke-test task so local DB stays spotless
    if created_task_id is not None:
        time.sleep(0.1)
        with SessionLocal() as db:
            t = db.get(SearchTask, created_task_id)
            if t is not None:
                db.delete(t)
                db.commit()


def main() -> None:
    test_pure_unit_logic()
    test_live_adapter_and_sse()
    print("PHASE3_BACKEND_VERIFY_PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("PHASE3_VERIFY_FAILED:", repr(exc), file=sys.stderr)
        raise
