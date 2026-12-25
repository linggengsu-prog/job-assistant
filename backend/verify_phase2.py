from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def main() -> None:
    created_files: list[str] = []
    with TestClient(app) as client:
        # 1. Health check (WAL + boss.exe detection without live network)
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        h = r.json()
        print("HEALTH:", json.dumps(h, ensure_ascii=False))
        assert h["ok"] is True
        assert h["data"]["sqlite_journal_mode"] == "wal"
        assert h["data"]["boss_cli_found"] is True
        assert h["data"]["ai_mode"] == "agent"

        # 2. Pre-seeded profile
        r = client.get("/api/profile")
        assert r.status_code == 200, r.text
        p = r.json()["data"]
        print("PROFILE:", p["target_city"], p["salary_min"], p["salary_max"], "v", p["profile_version"])
        assert p["target_city"] == "深圳"
        assert p["salary_min"] == 8000
        assert p["salary_max"] == 12000

        # 3. Settings API key masking + clean reset
        r = client.put(
            "/api/settings",
            json={
                "ai_mode": "openai_compatible",
                "api_base_url": "https://example.invalid/v1",
                "api_key": "sk-test-secret-12345678",
                "fast_model": "test-fast",
                "strong_model": "test-strong",
                "pii_redaction_enabled": True,
                "crawl_max_per_run": 15,
                "crawl_delay_min_sec": 3,
                "crawl_delay_max_sec": 8,
            },
        )
        assert r.status_code == 200, r.text
        s = client.get("/api/settings").json()["data"]
        print("SETTINGS_MASKED:", s["has_api_key"], s["api_key_masked"])
        assert s["has_api_key"] is True
        assert "sk-test-secret-12345678" not in json.dumps(s)

        r = client.put(
            "/api/settings",
            json={
                "ai_mode": "agent",
                "api_base_url": "",
                "clear_api_key": True,
                "fast_model": "",
                "strong_model": "",
                "pii_redaction_enabled": True,
                "crawl_max_per_run": 20,
                "crawl_delay_min_sec": 3,
                "crawl_delay_max_sec": 8,
            },
        )
        assert r.status_code == 200, r.text
        s2 = r.json()["data"]
        assert s2["ai_mode"] == "agent" and s2["has_api_key"] is False

        # 4. Overview & empty lists (honest zero state)
        ov = client.get("/api/overview").json()["data"]
        print("OVERVIEW_COUNTS:", ov["total_jobs"], ov["analyzed_jobs"], ov["favorite_jobs"])
        assert client.get("/api/jobs").status_code == 200
        assert client.get("/api/analyses").status_code == 200
        assert client.get("/api/tasks").status_code == 200

        # 5. Export JSON & CSV
        ej = client.get("/api/export?format=json")
        ec = client.get("/api/export?format=csv")
        assert ej.status_code == 200 and ej.json()["count"] == 0
        assert ec.status_code == 200 and ec.content.startswith(b"\xef\xbb\xbf")
        print("EXPORT_OK:", len(ej.content), len(ec.content))

        # 6. Backup + list + restore (Windows safe sqlite3 backup API)
        bk = client.post("/api/backup")
        assert bk.status_code == 200, bk.text
        bk_name = bk.json()["data"]["filename"]
        created_files.append(bk_name)
        lst = client.get("/api/backups").json()["data"]
        assert any(item["filename"] == bk_name for item in lst)

        rst = client.post("/api/backup/restore", json={"filename": bk_name})
        assert rst.status_code == 200, rst.text
        safety_name = rst.json()["data"]["safety_backup"]
        created_files.append(safety_name)
        print("BACKUP_RESTORE_OK:", bk_name, "safety:", safety_name)

        # 7. Path traversal guard
        bad_rst = client.post("/api/backup/restore", json={"filename": "../job_assistant.db"})
        assert bad_rst.status_code == 400 and bad_rst.json()["ok"] is False

        # 8. Unified 404 error envelope
        nf = client.get("/api/does-not-exist")
        assert nf.status_code == 404
        nf_body = nf.json()
        print("ERROR_404:", json.dumps(nf_body, ensure_ascii=False))
        assert nf_body["ok"] is False and nf_body["data"] is None
        assert nf_body["error"]["code"] == "HTTP_404"

    # Cleanup smoke-test backup artifacts
    for name in created_files:
        p = Path(settings.backup_dir) / name
        if p.exists():
            p.unlink()
    print("PHASE2_BACKEND_VERIFY_PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("VERIFY_FAILED:", repr(exc), file=sys.stderr)
        raise
