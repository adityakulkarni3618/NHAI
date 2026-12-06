"""DPRGuard FastAPI application with /health, /analyze, and /report exports."""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.extract import ProjectRecord, extract_project_record
from app.ingest import ingest_pdf
from app.observations import (
    Observation,
    build_observations,
    export_observations_csv,
    export_observations_docx,
)
from app.rules import SkippedRule, run_rules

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


# Non-persistent in-memory TTL store for generated observation exports.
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


app = FastAPI(title="DPRGuard API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _run_pipeline(pdf_bytes: bytes, filename: str) -> dict[str, object]:
    started = time.perf_counter()
    ingest_res = ingest_pdf(pdf_bytes)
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
        filename=filename,
        observations=observations,
        created_at=time.monotonic(),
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
        "filename": filename,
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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
async def analyze_dpr(file: Annotated[UploadFile, File(...)]) -> dict[str, object]:
    filename = file.filename or "uploaded.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF content-type is supported.")

    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="File exceeds 25 MB upload limit.")
        chunks.append(chunk)

    pdf_bytes = b"".join(chunks)
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")

    return _run_pipeline(pdf_bytes, filename)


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
        project_title=f"DPRGuard Review Report — {entry.filename}",
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="dprguard_{report_id}.docx"',
        },
    )
