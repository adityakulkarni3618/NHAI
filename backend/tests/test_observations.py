import csv
import io
from pathlib import Path

import httpx
from docx import Document

from app.extract import extract_project_record
from app.ingest import ingest_pdf
from app.observations import (
    build_observations,
    export_observations_csv,
    export_observations_docx,
)
from app.rules import run_rules

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample"


def test_observations_template_path_and_exports() -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_with_errors.pdf"))
    findings = run_rules(record).findings
    observations = build_observations(findings, llm_polish=False)

    assert len(observations) == 6
    assert [o.obs_id for o in observations] == [
        "OBS-001",
        "OBS-002",
        "OBS-003",
        "OBS-004",
        "OBS-005",
        "OBS-006",
    ]
    assert all(o.status == "pending" for o in observations)
    assert all(o.polish_mode == "template" for o in observations)
    assert all(o.suggested_action for o in observations)
    assert all(o.code_reference for o in observations)

    csv_bytes = export_observations_csv(observations)
    rows = list(csv.reader(io.StringIO(csv_bytes.decode("utf-8"))))
    assert rows[0][0] == "obs_id"
    assert rows[0][-1] == "reviewer_note"
    assert len(rows) == 7  # header + 6 observations

    observations[0].reviewer_note = "Verified with site division."
    csv_with_note = export_observations_csv(observations)
    rows_with_note = list(csv.reader(io.StringIO(csv_with_note.decode("utf-8"))))
    assert rows_with_note[1][-1] == "Verified with site division."

    docx_bytes = export_observations_docx(observations)
    doc = Document(io.BytesIO(docx_bytes))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "OBS-001" in full_text
    assert "OBS-006" in full_text


def test_observations_llm_polish_fallback_on_failure(monkeypatch: object) -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_with_errors.pdf"))
    findings = run_rules(record).findings

    def _failing_post(*args: object, **kwargs: object) -> object:
        raise httpx.ConnectError("simulated network error")

    monkeypatch.setenv("LLM_POLISH", "true")  # type: ignore[attr-defined]
    monkeypatch.setenv("LLM_API_KEY", "dummy-key")  # type: ignore[attr-defined]
    monkeypatch.setattr(httpx, "post", _failing_post)  # type: ignore[attr-defined]

    observations = build_observations(findings)
    assert len(observations) == 6
    assert all(o.polish_mode == "template_fallback" for o in observations)
    assert "48.0 msa" in observations[0].finding


def test_observations_llm_polish_rejects_changed_numbers(monkeypatch: object) -> None:
    record = extract_project_record(ingest_pdf(SAMPLE_DIR / "dpr_with_errors.pdf"))
    findings = run_rules(record).findings[:1]

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "choices": [
                    {"message": {"content": "Design traffic changed to 99 msa everywhere."}}
                ]
            }

    monkeypatch.setenv("LLM_POLISH", "true")  # type: ignore[attr-defined]
    monkeypatch.setenv("LLM_API_KEY", "dummy-key")  # type: ignore[attr-defined]
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: _FakeResp())  # type: ignore[attr-defined]

    observations = build_observations(findings)
    assert len(observations) == 1
    assert observations[0].polish_mode == "template_fallback"
    assert "48.0 msa" in observations[0].finding
