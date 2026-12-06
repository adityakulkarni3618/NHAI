from pathlib import Path

from app.ingest import ingest_pdf

SAMPLE_CLEAN_PDF = Path(__file__).resolve().parent.parent / "sample" / "dpr_clean.pdf"


def test_ingest_clean_pdf_pages_chapters_and_boq_tables() -> None:
    result = ingest_pdf(SAMPLE_CLEAN_PDF)

    assert result.page_count == 25
    assert len(result.pages) == 25

    expected_chapters = [
        "Cover / Front Matter",
        "Chapter 1: Project Summary",
        "Chapter 2: Traffic Survey",
        "Chapter 3: Geometric Design",
        "Chapter 4: Pavement Design",
        "Chapter 5: Structures",
        "Chapter 6: BOQ & Cost",
        "Chapter 7: Land Acquisition",
    ]
    for chapter in expected_chapters:
        assert chapter in result.chapter_map, f"Missing chapter {chapter}"
        assert len(result.chapter_map[chapter]) >= 1

    boq_pages = [p for p in result.pages if p.chapter == "Chapter 6: BOQ & Cost"]
    assert any(len(p.tables) >= 1 for p in boq_pages)
    assert any(p.page_type == "table" for p in boq_pages)


def test_ingest_scanned_page_handles_missing_ocr_gracefully() -> None:
    import pymupdf

    doc = pymupdf.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()

    result = ingest_pdf(pdf_bytes)
    assert result.page_count == 1
    page = result.pages[0]
    assert page.is_scanned is True
    assert page.page_type == "scanned"
    assert page.ocr_status in {"ocr_unavailable", "ocr_applied"}
