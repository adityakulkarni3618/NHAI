"""PDF ingestion, page classification, optional OCR fallback, and chapter segmentation."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Literal

import pdfplumber
import pymupdf
from pydantic import BaseModel, Field

SCANNED_TEXT_THRESHOLD = 40

CHAPTER_HEADING_RE = re.compile(
    r"(?im)^\s*(?:chapter|section)\s+(\d+)\s*[:\-–.]\s*([^\n]+?)\s*$"
)
STANDALONE_CHAPTER_RE = re.compile(
    r"(?im)^\s*(?:\d+(?:\.0)?\s*[:\-–.]?\s*)?(project\s+summary|executive\s+summary|traffic\s+survey|geometric\s+design|pavement\s+design|structures|bill\s+of\s+quantities|boq\s*&\s*cost|cost\s+estimate|land\s+acquisition)\s*$"
)
DRAWING_HINT_RE = re.compile(
    r"(?i)\b(general\s+arrangement\s+drawing|gad|cross[\s\-]?section|plan\s+and\s+profile|scale\s*1\s*:)\b"
)


class Page(BaseModel):
    page_no: int
    doc_name: str = ""
    doc_page_no: int | None = None
    text: str
    tables: list[list[list[str]]] = Field(default_factory=list)
    is_scanned: bool = False
    page_type: Literal["text", "table", "scanned", "drawing"] = "text"
    ocr_status: Literal["not_needed", "ocr_applied", "ocr_unavailable"] = "not_needed"
    chapter: str = "Cover / Front Matter"


class IngestResult(BaseModel):
    page_count: int
    pages: list[Page]
    chapter_map: dict[str, list[int]]


def _normalize_table(raw_table: list[list[str | None]]) -> list[list[str]]:
    cleaned: list[list[str]] = []
    for row in raw_table:
        cleaned_row = [(cell or "").strip() for cell in row]
        if any(cleaned_row):
            cleaned.append(cleaned_row)
    return cleaned


def _try_ocr_page(fitz_page: pymupdf.Page) -> tuple[str | None, bool]:
    """Attempt OCR via pytesseract if installed and available; never raise."""
    try:
        import pytesseract  # type: ignore[import-not-found]
        from PIL import Image
    except ImportError:
        return None, False

    try:
        pix = fitz_page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(img)
        return text.strip(), True
    except (OSError, RuntimeError, ValueError, pytesseract.TesseractError):
        return None, False


def detect_chapter_heading(text: str) -> str | None:
    """Return canonical chapter name if a chapter heading appears near the top of the page."""
    head = "\n".join(text.splitlines()[:12])
    match = CHAPTER_HEADING_RE.search(head)
    if match:
        num = match.group(1).strip()
        title = re.sub(r"\s+", " ", match.group(2)).strip()
        return f"Chapter {num}: {title}"
    standalone = STANDALONE_CHAPTER_RE.search(head)
    if standalone:
        title = re.sub(r"\s+", " ", standalone.group(1)).strip().title()
        return title
    return None


def segment_chapters(pages: list[Page]) -> dict[str, list[int]]:
    """Assign each page to a chapter by heading match, propagating active chapter forward."""
    current_chapter = "Cover / Front Matter"
    chapter_map: dict[str, list[int]] = {}

    for page in pages:
        detected = detect_chapter_heading(page.text)
        if detected:
            current_chapter = detected
        page.chapter = current_chapter
        chapter_map.setdefault(current_chapter, []).append(page.page_no)

    return chapter_map


def _ingest_single_pdf(
    pdf_bytes: bytes,
    doc_name: str,
    start_page_no: int,
    scanned_threshold: int,
) -> list[Page]:
    pages: list[Page] = []
    fitz_doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as plumber_doc:
            for idx in range(len(fitz_doc)):
                fitz_page = fitz_doc[idx]
                plumber_page = plumber_doc.pages[idx]

                raw_text = (fitz_page.get_text("text") or "").strip()
                is_scanned = len(raw_text) < scanned_threshold
                ocr_status: Literal["not_needed", "ocr_applied", "ocr_unavailable"] = "not_needed"
                text = raw_text

                if is_scanned:
                    ocr_text, ok = _try_ocr_page(fitz_page)
                    if ok and ocr_text is not None:
                        text = ocr_text
                        ocr_status = "ocr_applied"
                    else:
                        ocr_status = "ocr_unavailable"

                raw_tables = plumber_page.extract_tables() or []
                tables = [
                    norm
                    for tbl in raw_tables
                    if (norm := _normalize_table(tbl))
                ]

                drawings_count = len(fitz_page.get_drawings())
                if is_scanned:
                    if DRAWING_HINT_RE.search(text) or drawings_count > 30:
                        page_type: Literal["text", "table", "scanned", "drawing"] = "drawing"
                    else:
                        page_type = "scanned"
                elif DRAWING_HINT_RE.search(text) and drawings_count > 30 and not tables:
                    page_type = "drawing"
                elif tables:
                    page_type = "table"
                else:
                    page_type = "text"

                pages.append(
                    Page(
                        page_no=start_page_no + idx,
                        doc_name=doc_name,
                        doc_page_no=idx + 1,
                        text=text,
                        tables=tables,
                        is_scanned=is_scanned,
                        page_type=page_type,
                        ocr_status=ocr_status,
                    )
                )
    finally:
        fitz_doc.close()
    return pages


def ingest_pdf(
    source: str | Path | bytes,
    scanned_threshold: int = SCANNED_TEXT_THRESHOLD,
    doc_name: str = "",
) -> IngestResult:
    """Ingest a PDF file path or raw bytes into classified Page objects and a chapter map."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        pdf_bytes = path.read_bytes()
        resolved_name = doc_name or path.name
    else:
        pdf_bytes = source
        resolved_name = doc_name

    pages = _ingest_single_pdf(pdf_bytes, resolved_name, 1, scanned_threshold)
    chapter_map = segment_chapters(pages)
    return IngestResult(
        page_count=len(pages),
        pages=pages,
        chapter_map=chapter_map,
    )


def ingest_pdfs(
    sources: list[tuple[str, bytes]],
    scanned_threshold: int = SCANNED_TEXT_THRESHOLD,
) -> IngestResult:
    """Ingest a multi-PDF DPR package into a unified page sequence and chapter map."""
    pages: list[Page] = []
    next_page = 1
    for doc_name, pdf_bytes in sources:
        doc_pages = _ingest_single_pdf(pdf_bytes, doc_name, next_page, scanned_threshold)
        pages.extend(doc_pages)
        next_page += len(doc_pages)

    chapter_map = segment_chapters(pages)
    return IngestResult(
        page_count=len(pages),
        pages=pages,
        chapter_map=chapter_map,
    )


def render_page_png(
    pdf_bytes: bytes,
    zero_based_index: int,
    dpi: int = 144,
    highlight_terms: list[str] | None = None,
) -> bytes:
    """Render a single PDF page to PNG bytes, optionally highlighting matched evidence phrases."""
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        if zero_based_index < 0 or zero_based_index >= len(doc):
            raise IndexError("Page index out of range")
        page = doc[zero_based_index]
        if highlight_terms:
            for raw_term in highlight_terms:
                term = raw_term.strip()
                if len(term) < 2:
                    continue
                rects = page.search_for(term)
                for rect in rects[:8]:
                    shape = page.new_shape()
                    shape.draw_rect(rect)
                    shape.finish(
                        color=(0.88, 0.35, 0.08),
                        fill=(1.0, 0.92, 0.35),
                        fill_opacity=0.35,
                        width=1.2,
                    )
                    shape.commit()
        pix = page.get_pixmap(dpi=dpi)
        return pix.tobytes("png")
    finally:
        doc.close()
