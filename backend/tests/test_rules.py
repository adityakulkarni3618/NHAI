from pathlib import Path

from app.extract import ExtractedValue, ProjectRecord, extract_project_record
from app.ingest import ingest_pdf
from app.rules import get_registered_rules, run_rules

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"


def test_rules_registered() -> None:
    rule_ids = [r.id for r in get_registered_rules()]
    assert rule_ids == ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]


def test_clean_pdf_produces_zero_findings() -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_clean.pdf"))
    result = run_rules(record)
    assert result.findings == []
    assert result.skipped_rules == []


def test_errors_pdf_catches_all_six_planted_errors() -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_with_errors.pdf"))
    result = run_rules(record)

    found_rule_ids = [f.rule_id for f in result.findings]
    assert sorted(found_rule_ids) == ["R1", "R2", "R3", "R4", "R5", "R6"]
    for finding in result.findings:
        assert finding.evidence, f"{finding.rule_id} missing evidence"
        assert finding.code_reference


def test_empty_record_skips_safely_without_raising() -> None:
    result = run_rules(ProjectRecord())
    assert result.findings == []
    assert len(result.skipped_rules) == 8
    assert all("not enough data" in s.note for s in result.skipped_rules)


def test_r8_flags_substandard_geometric_and_subgrade_values() -> None:
    record = ProjectRecord(
        design_speed_kmph=ExtractedValue(
            value=80.0,
            unit="km/h",
            page=8,
            chapter="Chapter 3: Geometric Design",
            source_text_snippet="Ruling Design Speed | 80 km/h",
            confidence=0.95,
        ),
        lane_width_m=ExtractedValue(
            value=3.25,
            unit="m",
            page=8,
            chapter="Chapter 3: Geometric Design",
            source_text_snippet="Lane Width | 3.25 m",
            confidence=0.95,
        ),
        subgrade_cbr=ExtractedValue(
            value=3.5,
            unit="%",
            page=11,
            chapter="Chapter 4: Pavement Design",
            source_text_snippet="Subgrade CBR | 3.5 %",
            confidence=0.95,
        ),
    )
    result = run_rules(record)
    r8_findings = [f for f in result.findings if f.rule_id == "R8"]
    assert len(r8_findings) == 3
