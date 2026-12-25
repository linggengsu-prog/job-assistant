from __future__ import annotations

import re

_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d(?:[- ]?\d{4}){2}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_WECHAT_RE = re.compile(r"(微信(?:号)?\s*[:：]?\s*)([A-Za-z0-9_-]{5,32})")


def mask_resume_contacts(text: str) -> str:
    """导出脱敏版简历时遮蔽联系方式（保留可读占位符）。"""
    out = _ID_RE.sub("[身份证已脱敏]", text)

    def _mask_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) == 11:
            return f"{digits[:3]}-****-{digits[-4:]}"
        return "1XX-****-XXXX"

    out = _PHONE_RE.sub(_mask_phone, out)
    out = _EMAIL_RE.sub("***@***.com", out)
    out = _WECHAT_RE.sub(lambda m: f"{m.group(1)}已脱敏", out)
    return out


def redact_pii(
    text: str, extra_names: list[str] | None = None
) -> tuple[str, dict[str, str]]:
    """发送云端 LLM 前对常见个人敏感信息做占位符脱敏。"""
    mapping: dict[str, str] = {}
    out = text

    def _replace_with(pattern: re.Pattern[str], prefix: str, group_idx: int = 0) -> None:
        nonlocal out
        counter = 0

        def _sub(match: re.Match[str]) -> str:
            nonlocal counter
            val = match.group(group_idx)
            for k, v in mapping.items():
                if v == val:
                    return match.group(0).replace(val, k)
            counter += 1
            token = f"[{prefix}_{counter}]"
            mapping[token] = val
            return match.group(0).replace(val, token)

        out = pattern.sub(_sub, out)

    _replace_with(_ID_RE, "ID")
    _replace_with(_PHONE_RE, "PHONE")
    _replace_with(_EMAIL_RE, "EMAIL")
    _replace_with(_WECHAT_RE, "WECHAT", group_idx=2)

    if extra_names:
        idx = 0
        for name in extra_names:
            clean = (name or "").strip()
            if len(clean) >= 2 and clean in out:
                idx += 1
                token = f"[NAME_{idx}]"
                mapping[token] = clean
                out = out.replace(clean, token)

    return out, mapping


def restore_pii(text: str, mapping: dict[str, str]) -> str:
    out = text
    for token, original in mapping.items():
        out = out.replace(token, original)
    return out
