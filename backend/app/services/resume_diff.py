from __future__ import annotations

import difflib
import re
from typing import Any

# 忽略纯列表序号，如 "1." / "2、" / "(3)"
_LIST_INDEX_RE = re.compile(r"(?:^|\n)\s*(?:\d+[.、)）]|\(\d+\))\s*")
_NUMBER_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?(?:\s*(?:%|％|\+|万|千|亿|年|个月|天|类|份|台|套|场|条|个|人|次|项|K|k|W|w))?")


def _char_segments(left: str, right: str) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    left_segs: list[dict[str, str]] = []
    right_segs: list[dict[str, str]] = []

    def _append(target: list[dict[str, str]], op: str, text: str) -> None:
        if not text:
            return
        if target and target[-1]["op"] == op:
            target[-1]["text"] += text
        else:
            target.append({"op": op, "text": text})

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            _append(left_segs, "equal", left[i1:i2])
            _append(right_segs, "equal", right[j1:j2])
        elif tag == "delete":
            _append(left_segs, "delete", left[i1:i2])
        elif tag == "insert":
            _append(right_segs, "insert", right[j1:j2])
        elif tag == "replace":
            _append(left_segs, "delete", left[i1:i2])
            _append(right_segs, "insert", right[j1:j2])

    return left_segs, right_segs


def compute_resume_diff(base_text: str, tailored_text: str) -> dict[str, Any]:
    """计算原始简历与定制版之间的行级与字符级左右对照 Diff。"""
    base_lines = (base_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    tailored_lines = (tailored_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")

    matcher = difflib.SequenceMatcher(None, base_lines, tailored_lines, autojunk=False)
    rows: list[dict[str, Any]] = []
    added = 0
    removed = 0
    changed = 0
    unchanged = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                l_text = base_lines[i1 + offset]
                r_text = tailored_lines[j1 + offset]
                rows.append(
                    {
                        "type": "equal",
                        "left_line_no": i1 + offset + 1,
                        "left_text": l_text,
                        "right_line_no": j1 + offset + 1,
                        "right_text": r_text,
                        "left_segments": [{"op": "equal", "text": l_text}] if l_text else [],
                        "right_segments": [{"op": "equal", "text": r_text}] if r_text else [],
                    }
                )
                unchanged += 1
        elif tag == "delete":
            for i in range(i1, i2):
                l_text = base_lines[i]
                rows.append(
                    {
                        "type": "delete",
                        "left_line_no": i + 1,
                        "left_text": l_text,
                        "right_line_no": None,
                        "right_text": "",
                        "left_segments": [{"op": "delete", "text": l_text}] if l_text else [],
                        "right_segments": [],
                    }
                )
                removed += 1
        elif tag == "insert":
            for j in range(j1, j2):
                r_text = tailored_lines[j]
                rows.append(
                    {
                        "type": "insert",
                        "left_line_no": None,
                        "left_text": "",
                        "right_line_no": j + 1,
                        "right_text": r_text,
                        "left_segments": [],
                        "right_segments": [{"op": "insert", "text": r_text}] if r_text else [],
                    }
                )
                added += 1
        elif tag == "replace":
            pair_count = min(i2 - i1, j2 - j1)
            for k in range(pair_count):
                l_text = base_lines[i1 + k]
                r_text = tailored_lines[j1 + k]
                l_segs, r_segs = _char_segments(l_text, r_text)
                rows.append(
                    {
                        "type": "replace",
                        "left_line_no": i1 + k + 1,
                        "left_text": l_text,
                        "right_line_no": j1 + k + 1,
                        "right_text": r_text,
                        "left_segments": l_segs,
                        "right_segments": r_segs,
                    }
                )
                changed += 1
            for i in range(i1 + pair_count, i2):
                l_text = base_lines[i]
                rows.append(
                    {
                        "type": "delete",
                        "left_line_no": i + 1,
                        "left_text": l_text,
                        "right_line_no": None,
                        "right_text": "",
                        "left_segments": [{"op": "delete", "text": l_text}] if l_text else [],
                        "right_segments": [],
                    }
                )
                removed += 1
            for j in range(j1 + pair_count, j2):
                r_text = tailored_lines[j]
                rows.append(
                    {
                        "type": "insert",
                        "left_line_no": None,
                        "left_text": "",
                        "right_line_no": j + 1,
                        "right_text": r_text,
                        "left_segments": [],
                        "right_segments": [{"op": "insert", "text": r_text}] if r_text else [],
                    }
                )
                added += 1

    char_ratio = difflib.SequenceMatcher(
        None,
        (base_text or "").strip(),
        (tailored_text or "").strip(),
        autojunk=False,
    ).ratio()

    return {
        "stats": {
            "added_lines": added,
            "removed_lines": removed,
            "changed_lines": changed,
            "unchanged_lines": unchanged,
            "similarity_pct": round(char_ratio * 100.0, 1),
        },
        "rows": rows,
    }


def _extract_number_tokens(text: str) -> set[str]:
    cleaned = _LIST_INDEX_RE.sub("\n", text or "")
    raw_tokens = _NUMBER_TOKEN_RE.findall(cleaned)
    tokens: set[str] = set()
    for tok in raw_tokens:
        norm = re.sub(r"\s+", "", tok).replace("％", "%")
        # 保留含单位/百分比/年份或 >= 2 位数的有意义量化指标，排除单独出现的小序号
        if norm:
            tokens.add(norm)
    return tokens


def _extract_base_digit_cores(text: str) -> set[str]:
    cleaned = _LIST_INDEX_RE.sub("\n", text or "")
    return set(re.findall(r"\d+(?:\.\d+)?", cleaned))


def audit_truthfulness(base_text: str, tailored_text: str) -> dict[str, Any]:
    """真实性核验哨兵：检测定制版中是否出现原简历中不存在的新增数字/年份/量化指标。"""
    base_tokens = _extract_number_tokens(base_text)
    base_cores = _extract_base_digit_cores(base_text)
    tailored_tokens = _extract_number_tokens(tailored_text)

    new_numbers: list[str] = []
    for tok in sorted(tailored_tokens):
        if tok in base_tokens:
            continue
        core_match = re.match(r"\d+(?:\.\d+)?", tok)
        core = core_match.group(0) if core_match else tok
        # 若裸数字本身也在原简历中出现过（例如原简历 "30 台" 改写为 "30台" 或 "5 个" 改写为 "5项"），仅在完全未见过的数字时报警
        if core in base_cores:
            continue
        new_numbers.append(tok)

    passed = len(new_numbers) == 0
    if passed:
        message = "未检测到原简历之外的新增数字指标或年份，基础真实性核验通过。"
    else:
        preview = "、".join(new_numbers[:10])
        suffix = f" 等 {len(new_numbers)} 项" if len(new_numbers) > 10 else ""
        message = f"检测到原简历未出现的新增数字/指标：{preview}{suffix}，请人工核实是否真实！"

    return {
        "passed_basic_check": passed,
        "new_numbers_to_verify": new_numbers,
        "message": message,
    }
