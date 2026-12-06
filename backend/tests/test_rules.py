from pathlib import Path

from app.extract import ProjectRecord, extract_project_record
from app.ingest import ingest_pdf
from app.rules import get_registered_rules, run_rules

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"


def test_rules_registered() -> None:
    rule_ids = [r.id for r in get_registered_rules()]
    assert rule_ids == ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]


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
    assert len(result.skipped_rules) == 7
    assert all("not enough data" in s.note for s in result.skipped_rules)
