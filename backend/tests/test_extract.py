from pathlib import Path

from app.extract import extract_project_record
from app.ingest import ingest_pdf

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"


def test_extract_clean_pdf() -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_clean.pdf"))

    assert record.project_length_km.value == 42.5
    assert record.project_length_km.confidence > 0.9
    assert [v.value for v in record.design_traffic_msa] == [48.0, 48.0]
    assert record.subgrade_cbr.value == 8.0
    assert record.culvert_count_report.value == 38
    assert record.culvert_count_boq.value == 38
    assert len(record.chainage_sections) == 3
    assert sum(float(s.length_km.value or 0) for s in record.chainage_sections) == 42.5
    assert len(record.boq_lines) == 6
    assert record.boq_total.value == sum(float(line.amount.value or 0) for line in record.boq_lines)
    assert record.land_cost_in_summary.value == 185.0
    assert record.land_cost_in_chapter7.value == 185.0


def test_extract_errors_pdf() -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_with_errors.pdf"))

    assert record.project_length_km.value == 42.5
    assert [v.value for v in record.design_traffic_msa] == [48.0, 62.0]
    assert record.design_traffic_msa[0].page == 5
    assert record.design_traffic_msa[1].page == 11
    assert record.subgrade_cbr.value == 8.0
    assert record.culvert_count_report.value == 38
    assert record.culvert_count_boq.value == 36
    assert round(sum(float(s.length_km.value or 0) for s in record.chainage_sections), 2) == 41.8
    assert len(record.boq_lines) == 6
    assert record.boq_total.value != sum(float(line.amount.value or 0) for line in record.boq_lines)
    assert record.land_cost_in_summary.value == 185.0
    assert record.land_cost_in_chapter7.value is None
    assert record.land_cost_in_chapter7.confidence == 0.0
