from __future__ import annotations

from typing import Any

DIMENSION_SPECS: list[tuple[str, str, float]] = [
    ("salary_score", "薪资待遇", 25.0),
    ("growth_score", "职业发展", 25.0),
    ("match_score", "岗位匹配", 20.0),
    ("stability_score", "工作稳定性", 15.0),
    ("wlb_score", "工作生活平衡", 15.0),
]

VALID_LEVELS = {"强烈推荐", "建议了解", "谨慎评估", "暂不推荐"}


def _clamp(value: float | None, max_score: float) -> float | None:
    if value is None:
        return None
    return round(max(0.0, min(max_score, float(value))), 1)


def derive_recommend_level(total_score: float) -> str:
    if total_score >= 80.0:
        return "强烈推荐"
    if total_score >= 68.0:
        return "建议了解"
    if total_score >= 55.0:
        return "谨慎评估"
    return "暂不推荐"


def compute_weighted_score(
    *,
    salary_score: float | None,
    growth_score: float | None,
    match_score: float | None,
    stability_score: float | None,
    wlb_score: float | None,
    unknown_fields: list[str] | None = None,
    recommend_level: str | None = None,
) -> dict[str, Any]:
    raw_values = {
        "salary_score": salary_score,
        "growth_score": growth_score,
        "match_score": match_score,
        "stability_score": stability_score,
        "wlb_score": wlb_score,
    }
    clamped: dict[str, float | None] = {}
    known_weight = 0.0
    known_sum = 0.0
    merged_unknown: list[str] = [str(u).strip() for u in (unknown_fields or []) if str(u).strip()]

    for key, label, max_w in DIMENSION_SPECS:
        val = _clamp(raw_values[key], max_w)
        clamped[key] = val
        if val is not None:
            known_weight += max_w
            known_sum += val
        elif label not in merged_unknown:
            merged_unknown.append(label)

    completeness_pct = round(known_weight, 1)
    total_score = (
        round((known_sum / known_weight) * 100.0, 1) if known_weight > 0 else 0.0
    )
    level = (
        recommend_level
        if recommend_level and recommend_level in VALID_LEVELS
        else derive_recommend_level(total_score)
    )

    return {
        **clamped,
        "total_score": total_score,
        "completeness_pct": completeness_pct,
        "recommend_level": level,
        "unknown_fields": merged_unknown,
    }
