from __future__ import annotations

import html
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from app.errors import AppError
from app.services.pii import mask_resume_contacts

_SECTION_BRACKET_RE = re.compile(r"^【\s*(.+?)\s*】\s*$")
_SECTION_MD_RE = re.compile(r"^#{1,3}\s+(.+?)\s*$")
_SECTION_EQ_RE = re.compile(r"^={2,}\s*(.+?)\s*={2,}$")
_BULLET_RE = re.compile(r"^[-•*·]\s+(.+)$")
_PHONE_OR_EMAIL_HINT_RE = re.compile(
    r"(1[3-9]\d(?:[- ]?\d{4}){2}|@|微信|现居|求职意向|期望|电话|手机|邮箱)"
)
_DATE_OR_PIPE_RE = re.compile(r"([｜|]|20\d{2}\.\d{1,2})")


def _match_section_title(line: str) -> str | None:
    for pattern in (_SECTION_BRACKET_RE, _SECTION_MD_RE, _SECTION_EQ_RE):
        m = pattern.match(line)
        if m:
            return m.group(1).strip()
    return None


def _split_bullet_lead(body: str) -> tuple[str, str]:
    for sep in ("：", ":"):
        idx = body.find(sep)
        if 0 < idx <= 24:
            lead = body[:idx].strip()
            rest = body[idx + 1 :].strip()
            if lead and rest:
                return f"{lead}{sep}", rest
    return "", body


def parse_resume_structure(text: str) -> dict[str, Any]:
    """将标准中文纯文本/Markdown 简历解析为结构化排版树。"""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    header_lines: list[str] = []
    sections: list[dict[str, Any]] = []
    current_section: dict[str, Any] | None = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        sec_title = _match_section_title(line)
        if sec_title is not None:
            current_section = {"title": sec_title, "items": []}
            sections.append(current_section)
            continue

        if current_section is None:
            header_lines.append(line)
            continue

        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            lead, body = _split_bullet_lead(bullet_match.group(1).strip())
            current_section["items"].append(
                {"type": "bullet", "lead": lead, "text": body}
            )
            continue

        if _DATE_OR_PIPE_RE.search(line) and len(line) <= 100:
            current_section["items"].append({"type": "subheading", "text": line})
        else:
            current_section["items"].append({"type": "paragraph", "text": line})

    name = header_lines[0] if header_lines else "个人简历"
    headline_lines: list[str] = []
    contact_lines: list[str] = []
    for hl in header_lines[1:]:
        if _PHONE_OR_EMAIL_HINT_RE.search(hl):
            contact_lines.append(hl)
        else:
            headline_lines.append(hl)

    return {
        "name": name,
        "headline": " ｜ ".join(headline_lines),
        "contact": " ｜ ".join(contact_lines),
        "sections": sections,
    }


def _set_run_font(
    run: Any,
    *,
    size_pt: float,
    bold: bool = False,
    color_hex: str = "1E293B",
    font_name: str = "Microsoft YaHei",
    east_asia_name: str = "微软雅黑",
) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color_hex)
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), font_name)
    rfonts.set(qn("w:hAnsi"), font_name)
    rfonts.set(qn("w:eastAsia"), east_asia_name)
    rfonts.set(qn("w:cs"), font_name)


def _add_bottom_border(paragraph: Any, color_hex: str = "CBD5E1", sz: str = "6") -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="3" w:color="{color_hex}"/>'
        f"</w:pBdr>"
    )
    ppr.append(pbdr)


def export_resume_docx(text: str, *, mask_pii: bool = False) -> bytes:
    """导出 Windows Word 友好、微软雅黑 A4 排版的 .docx 字节流。"""
    source = mask_resume_contacts(text) if mask_pii else text
    parsed = parse_resume_structure(source)

    doc = Document()
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(1.4)
        section.bottom_margin = Cm(1.3)
        section.left_margin = Cm(1.6)
        section.right_margin = Cm(1.6)

    # 设置正文默认样式
    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(9.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    # 顶部姓名
    p_name = doc.add_paragraph()
    p_name.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_name.paragraph_format.space_before = Pt(0)
    p_name.paragraph_format.space_after = Pt(2)
    r_name = p_name.add_run(parsed["name"])
    _set_run_font(r_name, size_pt=17, bold=True, color_hex="0F172A")

    if parsed["headline"]:
        p_head = doc.add_paragraph()
        p_head.paragraph_format.space_before = Pt(0)
        p_head.paragraph_format.space_after = Pt(2)
        r_head = p_head.add_run(parsed["headline"])
        _set_run_font(r_head, size_pt=10, bold=True, color_hex="0F766E")

    if parsed["contact"]:
        p_ct = doc.add_paragraph()
        p_ct.paragraph_format.space_before = Pt(0)
        p_ct.paragraph_format.space_after = Pt(6)
        r_ct = p_ct.add_run(parsed["contact"])
        _set_run_font(r_ct, size_pt=8.8, bold=False, color_hex="475569")
        _add_bottom_border(p_ct, color_hex="0F766E", sz="12")
    else:
        _add_bottom_border(p_name, color_hex="0F766E", sz="12")

    # 正文章节
    for sec in parsed["sections"]:
        p_sec = doc.add_paragraph()
        p_sec.paragraph_format.space_before = Pt(8)
        p_sec.paragraph_format.space_after = Pt(3)
        p_sec.paragraph_format.keep_with_next = True
        r_sec = p_sec.add_run(sec["title"])
        _set_run_font(r_sec, size_pt=10.8, bold=True, color_hex="0F766E")
        _add_bottom_border(p_sec, color_hex="CBD5E1", sz="6")

        for item in sec["items"]:
            itype = item["type"]
            if itype == "subheading":
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(4)
                p.paragraph_format.space_after = Pt(1.5)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(item["text"])
                _set_run_font(r, size_pt=9.5, bold=True, color_hex="0F172A")
            elif itype == "bullet":
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.45)
                p.paragraph_format.first_line_indent = Cm(-0.32)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1.8)
                p.paragraph_format.line_spacing = 1.28
                r_dot = p.add_run("• ")
                _set_run_font(r_dot, size_pt=9.2, bold=True, color_hex="0F766E")
                if item.get("lead"):
                    r_lead = p.add_run(item["lead"])
                    _set_run_font(r_lead, size_pt=9.2, bold=True, color_hex="0F172A")
                r_body = p.add_run(item["text"])
                _set_run_font(r_body, size_pt=9.2, bold=False, color_hex="1E293B")
            else:
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.28
                r = p.add_run(item["text"])
                _set_run_font(r, size_pt=9.2, bold=False, color_hex="1E293B")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_resume_html(
    text: str, *, mask_pii: bool = False, title: str = "定制简历预览"
) -> str:
    """渲染自包含、零外链、A4 打印级 HTML 简历预览页面。"""
    source = mask_resume_contacts(text) if mask_pii else text
    parsed = parse_resume_structure(source)

    sections_html: list[str] = []
    for sec in parsed["sections"]:
        items_html: list[str] = []
        for item in sec["items"]:
            itype = item["type"]
            if itype == "subheading":
                items_html.append(
                    f'<div class="subheading">{html.escape(item["text"])}</div>'
                )
            elif itype == "bullet":
                lead_html = (
                    f'<strong class="lead">{html.escape(item["lead"])}</strong>'
                    if item.get("lead")
                    else ""
                )
                items_html.append(
                    f'<div class="bullet"><span class="dot">•</span>'
                    f'<span>{lead_html}{html.escape(item["text"])}</span></div>'
                )
            else:
                items_html.append(f'<p class="para">{html.escape(item["text"])}</p>')
        sections_html.append(
            f'<section class="sec">'
            f'<h2>{html.escape(sec["title"])}</h2>'
            f'{"".join(items_html)}'
            f"</section>"
        )

    headline_html = (
        f'<div class="headline">{html.escape(parsed["headline"])}</div>'
        if parsed["headline"]
        else ""
    )
    contact_html = (
        f'<div class="contact">{html.escape(parsed["contact"])}</div>'
        if parsed["contact"]
        else ""
    )
    pii_badge = (
        '<div class="pii-note">已启用联系方式脱敏（仅用于安全外发或预览核对）</div>'
        if mask_pii
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)}</title>
<style>
  @page {{
    size: A4;
    margin: 12mm 14mm;
  }}
  * {{
    box-sizing: border-box;
  }}
  body {{
    margin: 0;
    background: #eef2f6;
    color: #1e293b;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", sans-serif;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .page {{
    width: 210mm;
    min-height: 297mm;
    margin: 16px auto;
    padding: 13mm 15mm 14mm;
    background: #ffffff;
    box-shadow: 0 6px 24px rgba(15, 23, 42, 0.12);
    border-top: 5px solid #0f766e;
  }}
  .pii-note {{
    font-size: 11px;
    color: #b45309;
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 4px;
    padding: 4px 10px;
    margin-bottom: 10px;
  }}
  .header {{
    border-bottom: 2px solid #0f766e;
    padding-bottom: 9px;
    margin-bottom: 12px;
  }}
  h1 {{
    margin: 0 0 4px;
    font-size: 22px;
    font-weight: 700;
    color: #0f172a;
    letter-spacing: 0.5px;
  }}
  .headline {{
    font-size: 12.5px;
    font-weight: 600;
    color: #0f766e;
    margin-bottom: 3px;
  }}
  .contact {{
    font-size: 11.5px;
    color: #475569;
  }}
  .sec {{
    margin-top: 11px;
    break-inside: avoid;
  }}
  .sec h2 {{
    margin: 0 0 6px;
    padding-bottom: 3px;
    font-size: 13.5px;
    font-weight: 700;
    color: #0f766e;
    border-bottom: 1px solid #cbd5e1;
    letter-spacing: 0.3px;
  }}
  .subheading {{
    margin: 6px 0 3px;
    font-size: 12px;
    font-weight: 700;
    color: #0f172a;
  }}
  .bullet {{
    display: flex;
    align-items: flex-start;
    gap: 6px;
    font-size: 11.6px;
    color: #1e293b;
    margin: 2.5px 0;
    padding-left: 2px;
    break-inside: avoid;
  }}
  .bullet .dot {{
    color: #0f766e;
    font-weight: 700;
    line-height: 1.45;
  }}
  .bullet .lead {{
    color: #0f172a;
  }}
  .para {{
    margin: 3px 0;
    font-size: 11.6px;
    color: #334155;
  }}
  @media print {{
    body {{
      background: #ffffff;
    }}
    .page {{
      width: auto;
      min-height: auto;
      margin: 0;
      padding: 0;
      box-shadow: none;
      border-top: none;
    }}
    .pii-note {{
      display: none;
    }}
  }}
</style>
</head>
<body>
  <main class="page">
    {pii_badge}
    <header class="header">
      <h1>{html.escape(parsed["name"])}</h1>
      {headline_html}
      {contact_html}
    </header>
    {"".join(sections_html)}
  </main>
</body>
</html>"""


def _find_headless_browser() -> str | None:
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    if local_app:
        candidates.append(str(Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe"))
        candidates.append(str(Path(local_app) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
    for path in candidates:
        if path and Path(path).is_file():
            return path
    for cmd in ("chrome", "google-chrome", "chromium", "chromium-browser", "msedge"):
        found = shutil.which(cmd)
        if found:
            return found
    for linux_path in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"):
        if Path(linux_path).is_file():
            return linux_path
    return None


def export_resume_pdf(
    text: str, *, mask_pii: bool = False, title: str = "定制简历"
) -> bytes:
    """使用本机 Chrome/Edge 无头打印生成 A4 PDF 字节流。"""
    browser = _find_headless_browser()
    if not browser:
        raise AppError(
            503,
            "PDF_BROWSER_NOT_FOUND",
            "未在本机找到 Chrome 或 Edge 浏览器，无法直接生成 PDF；请先导出 Word (.docx) 或安装 Chrome/Edge。",
        )

    html_content = render_resume_html(text, mask_pii=mask_pii, title=title)
    env = os.environ.copy()
    for proxy_key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(proxy_key, None)

    with tempfile.TemporaryDirectory(prefix="job_resume_pdf_") as tmpdir:
        tmp_path = Path(tmpdir)
        html_path = tmp_path / "resume.html"
        pdf_path = tmp_path / "resume.pdf"
        html_path.write_text(html_content, encoding="utf-8")

        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-proxy-server",
            "--no-pdf-header-footer",
        ]
        if sys.platform != "win32":
            cmd.extend(["--no-sandbox", "--disable-dev-shm-usage"])
        cmd.extend([f"--print-to-pdf={pdf_path}", html_path.as_uri()])
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise AppError(504, "PDF_RENDER_TIMEOUT", "PDF 渲染超时（超过 30 秒），请重试或先导出 Word。") from exc
        except OSError as exc:
            raise AppError(500, "PDF_RENDER_ERROR", f"启动无头浏览器渲染 PDF 失败：{exc}") from exc

        if not pdf_path.is_file() or pdf_path.stat().st_size < 100:
            err_tail = (proc.stderr or proc.stdout or "").strip()[:240]
            raise AppError(
                500,
                "PDF_RENDER_FAILED",
                f"PDF 生成失败（退出码 {proc.returncode}）：{err_tail or '未产生输出文件'}",
            )

        data = pdf_path.read_bytes()
        if not data.startswith(b"%PDF-"):
            raise AppError(500, "PDF_INVALID_OUTPUT", "无头浏览器未输出有效的 PDF 文件头")
        return data


def _resolve_original_docx_bytes(rv: Any) -> bytes | None:
    """读取版本关联基础简历的存档 .docx 原件二进制（若存在）。"""
    from app.config import settings

    base = getattr(rv, "base_resume", None)
    if base is None:
        return None
    rel = (getattr(base, "original_file_path", "") or "").strip()
    ext = (getattr(base, "original_file_ext", "") or "").lower().lstrip(".")
    if not rel or ext != "docx":
        return None
    abs_path = (settings.data_path / rel).resolve()
    try:
        abs_path.relative_to(settings.data_path.resolve())
    except ValueError:
        return None
    if not abs_path.is_file():
        return None
    return abs_path.read_bytes()


def _load_version_patches(rv: Any) -> list[dict[str, Any]]:
    import json

    from app.services.docx_inplace import derive_docx_patches_from_text

    raw_patches = getattr(rv, "docx_patches_json", "") or "[]"
    try:
        patches = json.loads(raw_patches)
    except json.JSONDecodeError:
        patches = []
    if isinstance(patches, list) and patches:
        return patches

    base = getattr(rv, "base_resume", None)
    if base is None:
        return []
    try:
        slots = json.loads(getattr(base, "docx_slots_json", "") or "[]")
    except json.JSONDecodeError:
        slots = []
    if not isinstance(slots, list) or not slots:
        return []
    return derive_docx_patches_from_text(
        slots, getattr(base, "raw_text", "") or "", getattr(rv, "tailored_text", "") or ""
    )


def render_version_docx(rv: Any, *, mask_pii: bool = False) -> tuple[bytes, str]:
    """统一导出定制版本 .docx：若关联 Word 原件则 100% 原位保真修改，否则使用 A4 标准排版。"""
    from app.services.docx_inplace import apply_docx_patches_inplace

    preserve = bool(getattr(rv, "preserve_original_layout", False))
    original_bytes = _resolve_original_docx_bytes(rv) if preserve else None
    if original_bytes is not None:
        patches = _load_version_patches(rv)
        return (
            apply_docx_patches_inplace(
                original_bytes, patches, mask_pii=mask_pii, respect_locks=True
            ),
            "original-docx-inplace",
        )
    return export_resume_docx(rv.tailored_text, mask_pii=mask_pii), "standard-a4"


def render_version_pdf(rv: Any, *, mask_pii: bool = False) -> tuple[bytes, str]:
    """统一导出定制版本 .pdf：Word 原件优先通过 WPS COM 原样转 PDF，失败自动降级无头 Chrome。"""
    from app.services.docx_inplace import convert_docx_bytes_to_pdf_via_wps

    docx_bytes, docx_mode = render_version_docx(rv, mask_pii=mask_pii)
    if docx_mode == "original-docx-inplace":
        wps_pdf = convert_docx_bytes_to_pdf_via_wps(docx_bytes)
        if wps_pdf is not None:
            return wps_pdf, "original-docx-wps-pdf"

    return (
        export_resume_pdf(
            rv.tailored_text, mask_pii=mask_pii, title=getattr(rv, "version_name", "定制简历")
        ),
        "standard-a4-chrome-pdf",
    )


def materialize_version_files(
    rv: Any, *, mask_pii: bool = False
) -> tuple[str, str, str]:
    """将定制版本落盘为可直接发给 HR 的 .docx 与 .pdf 附件文件，返回相对 data 目录路径与排版模式。"""
    from app.config import settings

    settings.ensure_dirs()
    safe_label = re.sub(
        r'[\\/:*?"<>|\r\n\s]+',
        "_",
        f"{getattr(rv, 'target_company', '')}_{getattr(rv, 'target_role', '')}".strip("_"),
    )[:40] or f"job_{getattr(rv, 'job_id', rv.id)}"
    suffix = "_脱敏版" if mask_pii else ""
    stem = f"v{rv.id}_{safe_label}{suffix}"

    docx_bytes, docx_mode = render_version_docx(rv, mask_pii=mask_pii)
    docx_abs = settings.tailored_exports_dir / f"{stem}.docx"
    docx_abs.write_bytes(docx_bytes)

    pdf_mode = "standard-a4-chrome-pdf"
    pdf_bytes: bytes | None = None
    if docx_mode == "original-docx-inplace":
        from app.services.docx_inplace import convert_docx_bytes_to_pdf_via_wps

        pdf_bytes = convert_docx_bytes_to_pdf_via_wps(docx_bytes)
        if pdf_bytes is not None:
            pdf_mode = "original-docx-wps-pdf"
    if pdf_bytes is None:
        pdf_bytes = export_resume_pdf(
            rv.tailored_text, mask_pii=mask_pii, title=getattr(rv, "version_name", "定制简历")
        )
    pdf_abs = settings.tailored_exports_dir / f"{stem}.pdf"
    pdf_abs.write_bytes(pdf_bytes)

    docx_rel = docx_abs.relative_to(settings.data_path).as_posix()
    pdf_rel = pdf_abs.relative_to(settings.data_path).as_posix()
    return docx_rel, pdf_rel, pdf_mode
