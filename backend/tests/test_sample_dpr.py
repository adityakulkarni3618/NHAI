import json
from pathlib import Path

from scripts.make_sample_dpr import SAMPLE_DIR, generate_samples


def test_sample_dpr_files_and_planted_errors() -> None:
    generate_samples(SAMPLE_DIR)
    clean_pdf = SAMPLE_DIR / "dpr_clean.pdf"
    errors_pdf = SAMPLE_DIR / "dpr_with_errors.pdf"
    errors_json = SAMPLE_DIR / "planted_errors.json"

    assert clean_pdf.exists() and clean_pdf.stat().st_size > 0
    assert errors_pdf.exists() and errors_pdf.stat().st_size > 0
    assert errors_json.exists()

    data = json.loads(Path(errors_json).read_text(encoding="utf-8"))
    assert len(data) == 6
    ids = [entry["id"] for entry in data]
    assert ids == ["E1", "E2", "E3", "E4", "E5", "E6"]
    for entry in data:
        assert isinstance(entry["pages"], list) and len(entry["pages"]) >= 1
