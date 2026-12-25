from __future__ import annotations

import difflib
import io
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any

from docx import Document

from app.services.pii import mask_resume_contacts

_wps_lock = threading.Lock()

_PHONE_RE = re.compile(r"1[3-9]\d(?:[- ]?\d{4}){2}")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_WECHAT_RE = re.compile(r"微信(?:号)?\s*[:：]?\s*[A-Za-z0-9_-]{4,}")
_ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_BRACKET_SECTION_RE = re.compile(r"^【\s*.+?\s*】$")
_SHORT_SECTION_TITLES = {
    "核心优势",
    "个人优势",
    "自我评价",
    "工作经历",
    "工作经验",
    "项目经历",
    "项目经验",
    "教育背景",
    "教育经历",
    "技能与工具",
    "专业技能",
    "实习经历",
    "实习与实践",
    "AI 应用实践",
    "AI应用实践",
    "荣誉证书",
    "获奖情况",
    "校园经历",
    "求职意向",
}
_EDU_HINT_RE = re.compile(r"(本科|硕士|博士|大专|研究生|学院|大学)")
_DATE_RANGE_RE = re.compile(r"20\d{2}\.\d{1,2}")
_ORG_HINT_RE = re.compile(r"(公司|科技|有限|集团|银行|日报|中心|研究院|大学|学院|部\s*·)")


def _run_has_media(run: Any) -> bool:
    xml = run._r.xml or ""
    return ("<w:drawing" in xml) or ("<w:pict" in xml) or ("<w:object" in xml)


def _para_has_media(paragraph: Any) -> bool:
    return any(_run_has_media(r) for r in paragraph.runs)


def _iter_docx_paragraphs(doc: Document):
    """按文档顺序产出 (slot_id, paragraph, location) 并对合并单元格去重。"""
    for i, p in enumerate(doc.paragraphs):
        yield f"p:{i}", p, f"正文第 {i + 1} 段"
    for ti, table in enumerate(doc.tables):
        seen_tcs: set[int] = set()
        for ri, row in enumerate(table.rows):
            for ci, cell in enumerate(row.cells):
                tc_id = id(cell._tc)
                if tc_id in seen_tcs:
                    continue
                seen_tcs.add(tc_id)
                for pi, p in enumerate(cell.paragraphs):
                    yield (
                        f"t:{ti}:r:{ri}:c:{ci}:p:{pi}",
                        p,
                        f"表格{ti + 1} ({ri + 1},{ci + 1}) 第{pi + 1}段",
                    )


def _classify_slot_lock(text: str, non_empty_index: int) -> tuple[bool, str]:
    clean = text.strip()
    if not clean:
        return True, "空段落"

    # 1. 姓名首行（前 2 个非空槽位且短文本无标点）
    if non_empty_index <= 1 and len(clean) <= 10 and not any(ch in clean for ch in "｜|，,。:：•-"):
        return True, "姓名/个人身份"

    # 2. 联系方式行
    if (
        _PHONE_RE.search(clean)
        or _EMAIL_RE.search(clean)
        or _WECHAT_RE.search(clean)
        or _ID_RE.search(clean)
    ):
        return True, "联系方式"

    # 3. 章节标题
    norm_title = re.sub(r"\s+", "", clean)
    if _BRACKET_SECTION_RE.match(clean) or norm_title in _SHORT_SECTION_TITLES:
        return True, "章节标题"

    # 4. 学历 / 学校行
    if _EDU_HINT_RE.search(clean) and (len(clean) <= 80 or _DATE_RANGE_RE.search(clean)):
        return True, "学历与院校"

    # 5. 公司 + 起止时间行（不含具体bullet前缀）
    is_bullet = clean.startswith(("-", "•", "*", "·"))
    if not is_bullet and _DATE_RANGE_RE.search(clean) and (
        ("｜" in clean or "|" in clean) or _ORG_HINT_RE.search(clean)
    ):
        return True, "公司/经历时间"

    return False, ""


def extract_docx_slots(content: bytes) -> list[dict[str, Any]]:
    """提取 .docx 原件的全部非空文本槽位及标准严格模式锁定标记。"""
    doc = Document(io.BytesIO(content))
    slots: list[dict[str, Any]] = []
    non_empty_idx = 0
    for slot_id, para, location in _iter_docx_paragraphs(doc):
        text = para.text.strip()
        has_media = _para_has_media(para)
        if not text and not has_media:
            continue
        locked, reason = _classify_slot_lock(text, non_empty_idx)
        if not text and has_media:
            locked, reason = True, "图片/图标"
        slots.append(
            {
                "slot_id": slot_id,
                "text": text,
                "location": location,
                "locked": locked,
                "lock_reason": reason,
                "has_drawing": has_media,
            }
        )
        if text:
            non_empty_idx += 1
    return slots


def _split_lead_colon(text: str) -> tuple[str, str] | None:
    for sep in ("：", ":"):
        idx = text.find(sep)
        if 0 < idx <= 26:
            return text[: idx + 1], text[idx + 1 :]
    return None


def _replace_paragraph_text_preserve_style(paragraph: Any, new_text: str) -> None:
    """在保留字体、字号、颜色、加粗与图片/图标的前提下替换段落文字。"""
    text_runs = [r for r in paragraph.runs if not _run_has_media(r)]
    if not text_runs:
        paragraph.add_run(new_text)
        return

    # 识别「粗体前导词 + 普通正文」双段式样式（保留前导词加粗视觉层级）
    if len(text_runs) >= 2:
        first_is_bold = bool(text_runs[0].bold)
        second_is_plain = not bool(text_runs[1].bold)
        first_text = text_runs[0].text or ""
        split = _split_lead_colon(new_text)
        if (
            first_is_bold
            and second_is_plain
            and len(first_text.strip()) <= 28
            and split is not None
        ):
            lead_part, body_part = split
            text_runs[0].text = lead_part
            text_runs[1].text = body_part
            for extra in text_runs[2:]:
                extra.text = ""
            return

    # 默认保留首个纯文本 Run 的全部 XML rPr 格式，清空后续纯文本 Run
    text_runs[0].text = new_text
    for extra in text_runs[1:]:
        extra.text = ""


def derive_docx_patches_from_text(
    slots: list[dict[str, Any]],
    base_text: str,
    tailored_text: str,
) -> list[dict[str, Any]]:
    """当未显式传入 docx_patches 时，自动把纯文本修改映射回可编辑的 .docx 槽位（严格跳过锁定槽位）。"""
    base_lines = [
        ln.strip()
        for ln in (base_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if ln.strip()
    ]
    tailored_lines = [
        ln.strip()
        for ln in (tailored_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if ln.strip()
    ]
    if not base_lines or not tailored_lines or not slots:
        return []

    editable_by_norm: dict[str, list[dict[str, Any]]] = {}
    for s in slots:
        if s.get("locked"):
            continue
        raw = str(s.get("text") or "").strip()
        if not raw:
            continue
        norm = re.sub(r"\s+", " ", raw)
        editable_by_norm.setdefault(norm, []).append(s)

    def _find_matching_slot(orig_line: str) -> dict[str, Any] | None:
        norm = re.sub(r"\s+", " ", orig_line.strip())
        if norm in editable_by_norm and editable_by_norm[norm]:
            return editable_by_norm[norm].pop(0)
        # 去掉前导 bullet 符号后再试一次
        stripped = re.sub(r"^[-•*·]\s*", "", norm)
        if stripped in editable_by_norm and editable_by_norm[stripped]:
            return editable_by_norm[stripped].pop(0)
        best_ratio = 0.0
        best_key: str | None = None
        for key, bucket in editable_by_norm.items():
            if not bucket:
                continue
            ratio = difflib.SequenceMatcher(None, stripped, re.sub(r"^[-•*·]\s*", "", key)).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_key = key
        if best_key and best_ratio >= 0.72:
            return editable_by_norm[best_key].pop(0)
        return None

    matcher = difflib.SequenceMatcher(None, base_lines, tailored_lines, autojunk=False)
    patches: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "replace":
            continue
        pair_count = min(i2 - i1, j2 - j1)
        for k in range(pair_count):
            orig = base_lines[i1 + k]
            new = tailored_lines[j1 + k]
            if orig == new:
                continue
            slot = _find_matching_slot(orig)
            if slot is None:
                continue
            # 若原 Word 槽位没有手动写 "- " 符号（使用 Word 项目符号样式），剥离纯文本里的前导符号避免双圆点
            slot_orig = str(slot.get("text") or "")
            final_new = new
            if not slot_orig.startswith(("-", "•", "*", "·")) and new.startswith(("- ", "• ", "* ")):
                final_new = re.sub(r"^[-•*]\s+", "", new)
            patches.append(
                {
                    "slot_id": slot["slot_id"],
                    "original_text": slot_orig,
                    "new_text": final_new,
                    "reason": "由文本差异自动映射到 Word 原件可编辑槽位",
                }
            )
    return patches


def apply_docx_patches_inplace(
    original_bytes: bytes,
    patches: list[dict[str, Any]],
    *,
    mask_pii: bool = False,
    respect_locks: bool = True,
) -> bytes:
    """将文本补丁原位写入 .docx 字节流，100% 保留原版排版、表格、字体与图片。"""
    doc = Document(io.BytesIO(original_bytes))
    para_map: dict[str, Any] = {}
    lock_map: dict[str, bool] = {}

    non_empty_idx = 0
    for slot_id, para, _loc in _iter_docx_paragraphs(doc):
        para_map[slot_id] = para
        text = para.text.strip()
        locked, _reason = _classify_slot_lock(text, non_empty_idx)
        if not text and _para_has_media(para):
            locked = True
        lock_map[slot_id] = locked
        if text:
            non_empty_idx += 1

    for patch in patches:
        slot_id = str(patch.get("slot_id") or "").strip()
        if not slot_id or slot_id not in para_map:
            continue
        if respect_locks and lock_map.get(slot_id, False):
            continue
        new_text = str(patch.get("new_text") or "")
        _replace_paragraph_text_preserve_style(para_map[slot_id], new_text)

    if mask_pii:
        for _slot_id, para, _loc in _iter_docx_paragraphs(doc):
            for run in para.runs:
                if _run_has_media(run):
                    continue
                if run.text:
                    masked = mask_resume_contacts(run.text)
                    if masked != run.text:
                        run.text = masked
            # 若手机号被拆分到多个 Run 中，做段落级兜底脱敏
            full = para.text
            if full and (_PHONE_RE.search(full) or _EMAIL_RE.search(full) or _WECHAT_RE.search(full)):
                masked_full = mask_resume_contacts(full)
                if masked_full != full:
                    _replace_paragraph_text_preserve_style(para, masked_full)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def convert_docx_bytes_to_pdf_via_wps(docx_bytes: bytes, timeout: int = 35) -> bytes | None:
    """使用本机 WPS Office COM 接口将 .docx 原样导出为 PDF（非 Windows 或失败返回 None 供降级）。"""
    if sys.platform != "win32":
        return None
    with _wps_lock:
        with tempfile.TemporaryDirectory(prefix="job_wps_pdf_") as tmpdir:
            tmp = Path(tmpdir)
            docx_path = tmp / "input.docx"
            pdf_path = tmp / "output.pdf"
            docx_path.write_bytes(docx_bytes)

            in_escaped = str(docx_path).replace("'", "''")
            out_escaped = str(pdf_path).replace("'", "''")
            ps_script = (
                "$ErrorActionPreference = 'Stop'; "
                "$wps = $null; $doc = $null; "
                "try { "
                "$wps = New-Object -ComObject KWPS.Application; "
                "$wps.Visible = $false; "
                "try { $wps.DisplayAlerts = 0 } catch {}; "
                f"$doc = $wps.Documents.Open('{in_escaped}', $false, $true); "
                f"$doc.ExportAsFixedFormat('{out_escaped}', 17); "
                "} finally { "
                "if ($doc -ne $null) { try { $doc.Close($false) } catch {} }; "
                "if ($wps -ne $null) { try { $wps.Quit() } catch {} }; "
                "}"
            )
            try:
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.TimeoutExpired):
                return None

            if proc.returncode != 0 or not pdf_path.is_file():
                return None
            if pdf_path.stat().st_size < 1024:
                return None
            data = pdf_path.read_bytes()
            return data if data.startswith(b"%PDF-") else None
