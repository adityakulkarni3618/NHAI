import csv
import io
import time
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.main import _REPORT_STORE, app

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"
client = TestClient(app)


def test_analyze_clean_pdf_returns_zero_observations() -> None:
    pdf_bytes = (SAMPLE_DIR / "dpr_clean.pdf").read_bytes()
    resp = client.post(
        "/analyze",
        files={"file": ("dpr_clean.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["stats"]["total_observations"] == 0
    assert body["observations"] == []
    assert body["record"]["project_length_km"]["value"] == 42.5


def test_analyze_errors_pdf_and_download_reports() -> None:
    pdf_bytes = (SAMPLE_DIR / "dpr_with_errors.pdf").read_bytes()
    resp = client.post(
        "/analyze",
        files={"file": ("dpr_with_errors.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["stats"]["total_observations"] == 6
    assert len(body["observations"]) == 6
    report_id = body["report_id"]

    csv_resp = client.get(f"/report/{report_id}.csv")
    assert csv_resp.status_code == 200
    rows = list(csv.reader(io.StringIO(csv_resp.text)))
    assert len(rows) == 7

    docx_resp = client.get(f"/report/{report_id}.docx")
    assert docx_resp.status_code == 200
    doc = Document(io.BytesIO(docx_resp.content))
    assert any("OBS-001" in p.text for p in doc.paragraphs)


def test_analyze_rejects_non_pdf_and_oversized_files() -> None:
    resp_ext = client.post(
        "/analyze",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert resp_ext.status_code == 400

    resp_magic = client.post(
        "/analyze",
        files={"file": ("fake.pdf", b"NOT A PDF FILE", "application/pdf")},
    )
    assert resp_magic.status_code == 400

    big_payload = b"%PDF-" + (b"0" * (25 * 1024 * 1024 + 10))
    resp_big = client.post(
        "/analyze",
        files={"file": ("huge.pdf", big_payload, "application/pdf")},
    )
    assert resp_big.status_code == 400


def test_report_ttl_expiry_returns_404(monkeypatch: object) -> None:
    pdf_bytes = (SAMPLE_DIR / "dpr_clean.pdf").read_bytes()
    resp = client.post(
        "/analyze",
        files={"file": ("dpr_clean.pdf", pdf_bytes, "application/pdf")},
    )
    report_id = resp.json()["report_id"]
    _REPORT_STORE[report_id].created_at = time.monotonic() - 999999

    expired = client.get(f"/report/{report_id}.csv")
    assert expired.status_code == 404


def test_analyze_sample_endpoints_and_missing_report_404() -> None:
    clean_resp = client.post("/analyze-sample/clean")
    assert clean_resp.status_code == 200
    assert clean_resp.json()["stats"]["total_observations"] == 0

    err_resp = client.post("/analyze-sample/errors")
    assert err_resp.status_code == 200
    assert err_resp.json()["stats"]["total_observations"] == 6

    bad_variant = client.post("/analyze-sample/nonexistent")
    assert bad_variant.status_code == 404

    missing_docx = client.get("/report/missing123.docx")
    assert missing_docx.status_code == 404
