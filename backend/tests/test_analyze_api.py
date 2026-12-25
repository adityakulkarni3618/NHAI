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


def test_page_preview_png_and_reviewed_docx_export() -> None:
    err_resp = client.post("/analyze-sample/errors")
    assert err_resp.status_code == 200
    body = err_resp.json()
    report_id = body["report_id"]

    png_resp = client.get(f"/report/{report_id}/page/17.png?q=Granular%20Sub-Base|165,000,000")
    assert png_resp.status_code == 200
    assert png_resp.headers["content-type"] == "image/png"
    assert png_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    plain_png = client.get(f"/report/{report_id}/page/17.png")
    assert plain_png.status_code == 200
    assert png_resp.content != plain_png.content

    oob_resp = client.get(f"/report/{report_id}/page/999.png")
    assert oob_resp.status_code == 404

    edited_obs = body["observations"]
    edited_obs[0]["status"] = "accepted"
    edited_obs[0]["finding"] = "OFFICER VERIFIED: Traffic mismatch confirmed."
    edited_obs[0]["reviewer_note"] = "Confirmed against axle load sheet."

    docx_resp = client.post(
        "/export/docx",
        json={"filename": "dpr_with_errors.pdf", "observations": edited_obs},
    )
    assert docx_resp.status_code == 200
    doc = Document(io.BytesIO(docx_resp.content))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "OFFICER VERIFIED: Traffic mismatch confirmed." in full_text
    assert "Review Status: accepted" in full_text
    assert "Officer Remarks: Confirmed against axle load sheet." in full_text


def test_list_rules_endpoint() -> None:
    resp = client.get("/rules")
    assert resp.status_code == 200
    rules = resp.json()
    assert [r["id"] for r in rules] == [
        "R1",
        "R2",
        "R3",
        "R4",
        "R5",
        "R6",
        "R7",
        "R8",
        "R9",
        "R10",
    ]
    assert all(r["code_reference"] and r["severity"] for r in rules)


def test_analyze_package_multi_pdf_combines_volumes() -> None:
    import pymupdf

    d1 = pymupdf.open()
    p1 = d1.new_page()
    p1.insert_text((72, 72), "Chapter 2: Traffic Survey\nDesign Traffic: 48 msa")
    pdf1 = d1.tobytes()
    d1.close()

    d2 = pymupdf.open()
    p2 = d2.new_page()
    p2.insert_text((72, 72), "Chapter 4: Pavement Design\nDesign Traffic: 62 msa")
    pdf2 = d2.tobytes()
    d2.close()

    resp = client.post(
        "/analyze-package",
        files=[
            ("files", ("vol1_traffic.pdf", pdf1, "application/pdf")),
            ("files", ("vol2_pavement.pdf", pdf2, "application/pdf")),
        ],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["stats"]["page_count"] == 2
    r1_obs = [o for o in body["observations"] if o["rule_id"] == "R1"]
    assert len(r1_obs) == 1
    assert [ev["doc_name"] for ev in r1_obs[0]["evidence"]] == [
        "vol1_traffic.pdf",
        "vol2_pavement.pdf",
    ]
    png_vol2 = client.get(f"/report/{body['report_id']}/page/2.png")
    assert png_vol2.status_code == 200
    assert png_vol2.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_analyze_detects_r9_duplicate_boq_and_r10_chainage_gap(tmp_path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet

    pdf_path = tmp_path / "r9_r10.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
    styles = getSampleStyleSheet()
    tbl_style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)])

    story = [
        Paragraph("Chapter 3: Geometric Design", styles["Heading1"]),
        Table(
            [
                ["Section ID", "From Chainage", "To Chainage", "Length (km)"],
                ["SEC-01", "km 0+000", "km 10+000", "10.0"],
                ["SEC-02", "km 11+000", "km 20+000", "9.0"],
            ]
        ),
        Paragraph("Chapter 6: BOQ & Cost", styles["Heading1"]),
        Table(
            [
                ["Item Description", "Qty", "Unit", "Rate", "Amount"],
                ["Box Culvert", "4", "nos", "100000", "400000"],
                ["Box Culvert", "4", "nos", "100000", "400000"],
                ["BOQ Total", "", "", "", "800000"],
            ]
        ),
    ]
    story[1].setStyle(tbl_style)
    story[3].setStyle(tbl_style)
    doc.build(story)

    resp = client.post(
        "/analyze",
        files={"file": ("r9_r10.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert resp.status_code == 200
    rule_ids = {obs["rule_id"] for obs in resp.json()["observations"]}
    assert "R9" in rule_ids
    assert "R10" in rule_ids
