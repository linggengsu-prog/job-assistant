from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = str(ROOT / "backend" / ".venv" / "Scripts" / "python.exe")
if not Path(PYTHON).is_file():
    PYTHON = sys.executable


def main() -> None:
    print("=== V2.2 云端脱敏 Demo 模式隔离验证 ===")
    tmpdir = Path(tempfile.mkdtemp(prefix="job_demo_verify_"))
    try:
        env = dict(os.environ)
        env["DEMO_MODE"] = "true"
        env["DATA_DIR"] = str(tmpdir)
        env["PYTHONUTF8"] = "1"

        inner = r"""
import io, os, sys
from pathlib import Path
from docx import Document
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath("backend"))
from app.main import app

with TestClient(app) as client:
    # 1. Health & demo_mode flag
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True
    h = r.json()["data"]
    assert h["demo_mode"] is True, h
    assert h["counts"]["jobs"] == 12, h["counts"]
    print(f"[PASS] 1. Health ok (demo_mode=True, jobs={h['counts']['jobs']})")

    # 2. Overview persona #1 (8 qualified / 4 filtered)
    r = client.get("/api/overview")
    ov1 = r.json()["data"]
    assert ov1["total_jobs"] == 12 and ov1["qualified_jobs"] == 8 and ov1["filtered_jobs"] == 4, ov1
    assert ov1["personas_count"] == 2
    print(f"[PASS] 2. Persona #1 overview: qualified={ov1['qualified_jobs']}, filtered={ov1['filtered_jobs']}")

    # 3. Switch to Persona #2 -> counts change
    ps = client.get("/api/personas").json()["data"]
    p2 = next(p for p in ps if p["id"] != ov1["active_persona"]["id"])
    r_sw = client.post(f"/api/personas/{p2['id']}/activate")
    assert r_sw.status_code == 200
    ov2 = client.get("/api/overview").json()["data"]
    assert ov2["qualified_jobs"] == 6 and ov2["filtered_jobs"] == 6, ov2
    print(f"[PASS] 3. Multi-persona isolation verified: Persona #2 qualified={ov2['qualified_jobs']}, filtered={ov2['filtered_jobs']}")

    # 4. Boss status demo sandbox
    bs = client.get("/api/boss/status").json()["data"]
    assert bs["auth_state"] == "demo_sandbox" and bs["connected"] is False
    assert client.post("/api/boss/launch-login-browser").status_code == 400
    assert client.post("/api/jobs/search", json={"keywords": ["AI"]}).status_code == 400
    assert client.post("/api/backup/restore", json={"filename": "fake.db"}).status_code == 403
    print("[PASS] 4. Demo safety guards verified (BOSS status/search/login/restore blocked cleanly)")

    # 5. Demo resume & inplace DOCX + PDF export
    vs = client.get("/api/resume-versions").json()["data"]
    assert len(vs) == 1 and vs[0]["truthfulness_audit"]["passed_basic_check"] is True
    vid = vs[0]["id"]
    rd = client.get(f"/api/resume-versions/{vid}/export/docx?mask_pii=1")
    assert rd.status_code == 200 and rd.content[:2] == b"PK"
    doc = Document(io.BytesIO(rd.content))
    txt = "\n".join(p.text for p in doc.paragraphs)
    assert "138-0000-2026" not in txt and "138-****-2026" in txt
    assert len(doc.inline_shapes) == 1
    rp = client.get(f"/api/resume-versions/{vid}/export/pdf?mask_pii=0")
    assert rp.status_code == 200 and rp.content.startswith(b"%PDF-") and len(rp.content) > 5000
    print(f"[PASS] 5. Demo DOCX (masked+image, {len(rd.content)}B) & PDF ({len(rp.content)}B, mode={rp.headers.get('x-layout-mode')})")

    # 6. Simulated delivery confirm-send & open-folder guard
    ds = client.get("/api/deliveries").json()["data"]
    assert ds["counts"]["total"] == 2 and ds["counts"]["pending_confirm"] == 1
    pending = next(d for d in ds["items"] if d["status"] == "pending_confirm")
    ro = client.post(f"/api/deliveries/{pending['id']}/open-folder").json()["data"]
    assert ro["opened"] is False and ro["demo_mode"] is True
    rs = client.post(f"/api/deliveries/{pending['id']}/confirm-send", json={}).json()["data"]
    assert rs["sent"] is True and rs["demo_simulated"] is True and rs["delivery"]["status"] == "greeted"
    print("[PASS] 6. Demo simulated delivery & open-folder friendly guard verified")

print("=== ALL DEMO MODE CHECKS PASSED ===")
"""
        proc = subprocess.run(
            [PYTHON, "-c", inner],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        print(proc.stdout)
        if proc.returncode != 0:
            print(proc.stderr)
            raise SystemExit(proc.returncode)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
        print(f"[PASS] Cleaned isolated temp dir: {tmpdir}")


if __name__ == "__main__":
    main()
