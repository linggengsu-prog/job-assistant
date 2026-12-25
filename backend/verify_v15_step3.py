from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def main() -> None:
    client = TestClient(app)

    r = client.get("/api/overview")
    assert r.status_code == 200 and r.json()["ok"], r.text
    data = r.json()["data"]

    assert data["total_jobs"] == 32, f"expected 32 total_jobs, got {data['total_jobs']}"
    assert data["qualified_jobs"] == 13, f"expected 13 qualified, got {data['qualified_jobs']}"
    assert data["filtered_jobs"] == 19, f"expected 19 filtered, got {data['filtered_jobs']}"

    analytics = data.get("analytics")
    assert isinstance(analytics, dict), "missing analytics object in /api/overview"

    funnel = analytics["funnel"]
    assert len(funnel) == 5, f"expected 5 funnel stages, got {len(funnel)}"
    assert funnel[0]["count"] == 32 and funnel[1]["count"] == 13 and funnel[2]["count"] == 13, funnel
    print("[PASS] analytics.funnel:", json.dumps(funnel, ensure_ascii=False))

    points = analytics["quadrant_points"]
    assert len(points) == 13, f"expected 13 quadrant points, got {len(points)}"
    for p in points:
        for req in ("job_id", "title", "company_name", "salary_mid_k", "total_score", "verdict_light"):
            assert req in p, f"missing {req} in quadrant point {p}"
        assert p["salary_mid_k"] is not None, f"missing salary_mid_k in {p}"
    print(f"[PASS] analytics.quadrant_points: {len(points)} valid scatter points")

    districts = analytics["district_distribution"]
    assert len(districts) >= 3 and sum(d["count"] for d in districts) == 13, districts
    print("[PASS] analytics.district_distribution:", json.dumps(districts, ensure_ascii=False))

    verdicts = analytics["verdict_distribution"]
    assert verdicts["green"] == 6 and verdicts["yellow"] == 7 and verdicts["red"] == 0, verdicts
    print("[PASS] analytics.verdict_distribution:", json.dumps(verdicts, ensure_ascii=False))

    top_picks = analytics["top_picks"]
    assert len(top_picks) == 5, top_picks
    assert all(tp["verdict_light"] == "green" for tp in top_picks), f"expected green-first top_picks: {top_picks}"
    print("[PASS] analytics.top_picks:", json.dumps(top_picks, ensure_ascii=False))

    print("[PASS] ALL V1.5 Step 3 assertions passed (32 real jobs preserved).")


if __name__ == "__main__":
    main()
