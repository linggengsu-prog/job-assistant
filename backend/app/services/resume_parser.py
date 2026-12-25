from __future__ import annotations

import hashlib
import io
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.errors import AppError

MAX_RESUME_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def hash_text(text: str) -> str:
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()


def _decode_text_bytes(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _extract_docx(content: bytes) -> str:
    doc = Document(io.BytesIO(content))
    lines: list[str] = []
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            lines.append(txt)
    for table in doc.tables:
        for row in table.rows:
            seen_cells: list[str] = []
            for cell in row.cells:
                val = " ".join(part.strip() for part in cell.text.splitlines() if part.strip())
                if val and (not seen_cells or seen_cells[-1] != val):
                    seen_cells.append(val)
            if seen_cells:
                lines.append(" | ".join(seen_cells))
    return "\n".join(lines).strip()


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    pages: list[str] = []
    for page in reader.pages:
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(txt)
    return "\n\n".join(pages).strip()


def parse_resume_bytes(filename: str, content: bytes) -> tuple[str, str]:
    if not content:
        raise AppError(400, "EMPTY_FILE", "上传的简历文件为空")
    if len(content) > MAX_RESUME_BYTES:
        raise AppError(400, "FILE_TOO_LARGE", "简历文件超过 10 MB 限制")

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            400,
            "UNSUPPORTED_FILE_TYPE",
            f"暂不支持 {ext or '未知'} 格式，请上传 PDF、DOCX、TXT 或 MD 文件",
        )

    try:
        if ext in (".txt", ".md"):
            text = _decode_text_bytes(content).strip()
            file_type = ext.lstrip(".")
        elif ext == ".docx":
            text = _extract_docx(content)
            file_type = "docx"
        else:
            text = _extract_pdf(content)
            file_type = "pdf"
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            422,
            "RESUME_PARSE_FAILED",
            f"简历解析失败：{exc.__class__.__name__}",
        ) from exc

    if not text:
        if ext == ".pdf":
            raise AppError(
                422,
                "PDF_NO_TEXT",
                "该 PDF 未提取到可读文字（可能是纯扫描图片），请转为文字版 PDF / DOCX 或直接粘贴简历内容",
            )
        raise AppError(422, "RESUME_EMPTY_TEXT", "未从文件中提取到有效文字内容")

    return file_type, text
