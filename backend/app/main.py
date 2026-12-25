"""DPRGuard FastAPI application with /health, /analyze, /analyze-package, and /report exports."""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from app.extract import ProjectRecord, extract_project_record
from app.ingest import IngestResult, ingest_pdf, ingest_pdfs, render_page_png
from app.observations import (
    Observation,
    build_observations,
    export_observations_csv,
    export_observations_docx,
)
from app.rules import SkippedRule, get_registered_rules, run_rules

logger = logging.getLogger("dprguard.api")

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
REPORT_TTL_SECONDS = int(os.getenv("REPORT_TTL_SECONDS", "3600"))
SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"


@dataclass
class StoredReport:
    """In-memory non-persistent report cache entry (lost on worker restart)."""

    report_id: str
    filename: str
    observations: list[Observation]
    created_at: float
    page_sources: list[tuple[bytes, int]] = field(default_factory=list)


class ReviewedDocxRequest(BaseModel):
    filename: str = "dpr_review.pdf"
    observations: list[Observation]


# Non-persistent in-memory TTL store for generated observation exports and page previews.
_REPORT_STORE: dict[str, StoredReport] = {}


def _prune_expired_reports(now: float | None = None) -> None:
    current = now if now is not None else time.monotonic()
    expired_keys = [
        key
        for key, entry in _REPORT_STORE.items()
        if (current - entry.created_at) > REPORT_TTL_SECONDS
    ]
    for key in expired_keys:
        _REPORT_STORE.pop(key, None)


def get_allowed_origins() -> list[str]:
    raw = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(title="DPRGuard API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _finalize_analysis(
    ingest_res: IngestResult,
    display_name: str,
    page_sources: list[tuple[bytes, int]],
    started: float,
) -> dict[str, object]:
    record: ProjectRecord = extract_project_record(ingest_res)
    rule_res = run_rules(record)
    observations = build_observations(rule_res.findings)

    severity_counts = {"Critical": 0, "Major": 0, "Minor": 0, "Advisory": 0}
    for obs in observations:
        severity_counts[obs.severity] = severity_counts.get(obs.severity, 0) + 1

    page_types: dict[str, int] = {}
    for page in ingest_res.pages:
        page_types[page.page_type] = page_types.get(page.page_type, 0) + 1

    _prune_expired_reports()
    report_id = uuid.uuid4().hex[:12]
    _REPORT_STORE[report_id] = StoredReport(
        report_id=report_id,
        filename=display_name,
        observations=observations,
        created_at=time.monotonic(),
        page_sources=page_sources,
    )

    elapsed_ms = round((time.perf_counter() - started) * 1000)
    logger.info(
        "Completed analysis report_id=%s pages=%d observations=%d duration_ms=%d",
        report_id,
        ingest_res.page_count,
        len(observations),
        elapsed_ms,
    )

    skipped_dicts = [
        SkippedRule(rule_id=s.rule_id, note=s.note).model_dump()
        for s in rule_res.skipped_rules
    ]

    return {
        "report_id": report_id,
        "filename": display_name,
        "record": record.model_dump(),
        "observations": [obs.model_dump() for obs in observations],
        "stats": {
            "page_count": ingest_res.page_count,
            "total_observations": len(observations),
            "severity_counts": severity_counts,
            "chapters_detected": len(record.chapters_present),
            "page_types": page_types,
            "skipped_rules": skipped_dicts,
            "processing_ms": elapsed_ms,
        },
    }


def _run_pipeline(pdf_bytes: bytes, filename: str) -> dict[str, object]:
    started = time.perf_counter()
    ingest_res = ingest_pdf(pdf_bytes, doc_name=filename)
    page_sources = [(pdf_bytes, idx) for idx in range(ingest_res.page_count)]
    return _finalize_analysis(ingest_res, filename, page_sources, started)


async def _read_validated_pdf(file: UploadFile, running_total: int) -> tuple[str, bytes, int]:
    filename = file.filename or "uploaded.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF content-type is supported.")

    chunks: list[bytes] = []
    total_size = running_total
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="Total upload exceeds 25 MB limit.")
        chunks.append(chunk)

    pdf_bytes = b"".join(chunks)
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")
    return filename, pdf_bytes, total_size


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/rules")
def list_rules() -> list[dict[str, str]]:
    """Return all registered validation rules with their severity and code references."""
    return [
        {
            "id": rule.id,
            "title": rule.title,
            "severity": rule.severity,
            "code_reference": rule.code_reference,
        }
        for rule in get_registered_rules()
    ]


@app.post("/analyze")
async def analyze_dpr(file: Annotated[UploadFile, File(...)]) -> dict[str, object]:
    filename, pdf_bytes, _ = await _read_validated_pdf(file, 0)
    return _run_pipeline(pdf_bytes, filename)


@app.post("/analyze-package")
async def analyze_dpr_package(
    files: Annotated[list[UploadFile], File(...)],
) -> dict[str, object]:
    """Analyze a multi-PDF DPR package (e.g., Main Report + BOQ + Structures) as one submission."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one PDF file is required.")

    started = time.perf_counter()
    sources: list[tuple[str, bytes]] = []
    running_total = 0
    for upload in files:
        filename, pdf_bytes, running_total = await _read_validated_pdf(upload, running_total)
        sources.append((filename, pdf_bytes))

    ingest_res = ingest_pdfs(sources)
    bytes_by_doc = {name: data for name, data in sources}
    page_sources = [
        (bytes_by_doc[p.doc_name], (p.doc_page_no or 1) - 1)
        for p in ingest_res.pages
    ]
    display_name = (
        sources[0][0]
        if len(sources) == 1
        else f"{sources[0][0]} (+{len(sources) - 1} files)"
    )
    return _finalize_analysis(ingest_res, display_name, page_sources, started)


@app.post("/analyze-sample/{variant}")
def analyze_sample_dpr(variant: str) -> dict[str, object]:
    """Run analysis directly on a built-in synthetic sample PDF (clean or errors)."""
    sample_map = {
        "clean": SAMPLE_DIR / "dpr_clean.pdf",
        "errors": SAMPLE_DIR / "dpr_with_errors.pdf",
    }
    sample_path = sample_map.get(variant)
    if sample_path is None or not sample_path.exists():
        raise HTTPException(status_code=404, detail="Unknown sample DPR variant.")
    return _run_pipeline(sample_path.read_bytes(), sample_path.name)


def _get_stored_report(report_id: str) -> StoredReport:
    _prune_expired_reports()
    entry = _REPORT_STORE.get(report_id)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found or expired (reports are stored temporarily in memory).",
        )
    return entry


@app.get("/report/{report_id}.csv")
def download_report_csv(report_id: str) -> Response:
    entry = _get_stored_report(report_id)
    csv_bytes = export_observations_csv(entry.observations)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="dprguard_{report_id}.csv"',
        },
    )


@app.get("/report/{report_id}.docx")
def download_report_docx(report_id: str) -> Response:
    entry = _get_stored_report(report_id)
    docx_bytes = export_observations_docx(
        entry.observations,
        project_title=f"DPRGuard Review Report: {entry.filename}",
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="dprguard_{report_id}.docx"',
        },
    )


@app.post("/export/docx")
def export_reviewed_docx(payload: ReviewedDocxRequest) -> Response:
    """Export officer-reviewed observations (including edits/statuses) directly to DOCX."""
    docx_bytes = export_observations_docx(
        payload.observations,
        project_title=f"DPRGuard Reviewed Report: {payload.filename}",
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": 'attachment; filename="dprguard_reviewed.docx"',
        },
    )


@app.get("/report/{report_id}/page/{page_no}.png")
def preview_report_page(
    report_id: str,
    page_no: int,
    q: str | None = None,
) -> Response:
    """Render a 1-based page from the uploaded/sample PDF as a PNG, with optional evidence highlight."""
    entry = _get_stored_report(report_id)
    if page_no < 1 or page_no > len(entry.page_sources):
        raise HTTPException(status_code=404, detail="Requested page number out of range.")
    pdf_bytes, local_idx = entry.page_sources[page_no - 1]
    highlight_terms = [part.strip() for part in q.split("|") if part.strip()] if q else None
    png_bytes = render_page_png(pdf_bytes, local_idx, highlight_terms=highlight_terms)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=300"},
    )
