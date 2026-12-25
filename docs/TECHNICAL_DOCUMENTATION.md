# DPRGuard: Technical Documentation

## 1. System Architecture

```mermaid
flowchart LR
    U[Reviewing Officer / Browser] -->|Upload PDF <= 25 MB| FE[Next.js Reviewer Dashboard]
    FE -->|POST /analyze| API[FastAPI Backend]
    API --> ING[1. Ingestion & Page Classifier\nPyMuPDF + pdfplumber + OCR fallback]
    ING --> SEG[2. Chapter Segmenter\nHeading Match -> Chapter 1..7]
    SEG --> EXT[3. Structured Extractor\nRegex + Table Parser -> ProjectRecord]
    EXT --> VAL[4. Rule Engine\nR1-R8 + YAML Checklist]
    VAL --> OBS[5. Observation Generator\nTemplates + Optional Number-Guarded LLM]
    OBS --> EXP[6. Report Exporters\nCSV & DOCX via python-docx]
    EXP -->|GET /report/id.csv & .docx| FE
```

## 2. Module Implementation & Validation Logic

### 2.1 Ingestion (`backend/app/ingest.py`)
- Reads PDF bytes with `pymupdf` and `pdfplumber`.
- Extracts page text and normalized table matrices.
- Marks pages with `< 40` characters of text as `is_scanned=True`.
- Runs `pytesseract` OCR only when installed and working; otherwise sets `ocr_status="ocr_unavailable"` and continues.
- Classifies each page as `text`, `table`, `scanned`, or `drawing` (based on drawing keywords and vector path counts).
- Assigns chapters (`Cover / Front Matter`, `Chapter 1`-`Chapter 7`) by matching top-of-page headings.

### 2.2 Structured Extraction (`backend/app/extract.py`)
Each extracted field uses the `ExtractedValue` schema:
```json
{
  "value": 48.0,
  "unit": "msa",
  "page": 5,
  "chapter": "Chapter 2: Traffic Survey",
  "source_text_snippet": "Station T-1 (km 8+200) | 18,450 | 4,120 | 48 msa",
  "confidence": 0.97
}
```
- Unfound fields remain `value: null` with `confidence: 0.0`.
- `design_traffic_msa` collects every unique `(page, value)` occurrence across the report so cross-chapter mismatches are surfaced.

### 2.3 Validation Rules (`backend/app/rules/checks.py`)

| Rule ID | Title | Severity | Reference Standard | Validation Logic |
|---|---|---|---|---|
| `R1` | Design Traffic Consistency | `Critical` | IRC:37-2018 Cl. 4.4 / MoRTH | Flags when `design_traffic_msa` values differ across chapters. |
| `R2` | Project Length vs Chainage Sum | `Critical` | IRC:SP:84 / NHAI Schedule-A | Flags when `abs(project_length_km - sum(sections)) / project_length_km > 0.005`. |
| `R3` | Culvert Count (Report vs BOQ) | `Major` | IRC:SP:13 / MoRTH BOQ | Flags when Structures chapter culvert count disagrees with BOQ quantity. |
| `R4` | BOQ Line Arithmetic | `Critical` | NHAI Works Manual | Flags any BOQ line where `abs(qty * rate - amount) > 1.0` INR. |
| `R5` | BOQ Total Reconciliation | `Critical` | NHAI Cost Estimate | Flags when `abs(boq_total - sum(line.amount)) > 1.0` INR. |
| `R6` | Land Acquisition Cross-Reference | `Major` | NHAI Model DPR Checklist | Flags if Land Acquisition cost appears in Ch. 6 summary but is missing or mismatched in Ch. 7. |
| `R7` | Required DPR Chapters | `Major` | NHAI Standard DPR Format | Verifies all chapters in `required_chapters.yaml` (`Chapter 1`-`Chapter 7`) are present. |
| `R8` | Geometric & Subgrade Thresholds | `Minor` | IRC:SP:84 Cl. 2.2, 2.5 / IRC:37 | Flags `design_speed < 100 km/h`, `lane_width < 3.5 m`, or `subgrade_cbr < 5%`. |
| `R9` | Duplicate BOQ Line Items | `Major` | NHAI Works Manual | Flags repeated BOQ item descriptions to prevent double-counted quantities. |
| `R10` | Chainage Gap & Overlap Check | `Major` | IRC:SP:84 / NHAI Schedule-A | Flags gaps or overlaps `> 0.01 km` between consecutive alignment sections. |

All rules return `([], "not enough data: ...")` when prerequisite fields are null so partial PDFs never raise exceptions.

### 2.4 Observation Generator & Exports (`backend/app/observations.py`)
- Converts findings into `OBS-001`..`OBS-NNN` with `status="pending"` and optional `reviewer_note`.
- Uses deterministic templates by default (`LLM_POLISH=false`).
- When `LLM_POLISH=true`, checks that all numeric tokens in the rewritten text match the original (`_numbers_preserved`); any API error or number mismatch reverts to template text (`polish_mode="template_fallback"`).
- Exports UTF-8 CSV and formatted DOCX (`python-docx`) with officer review notices, remarks, and supporting page snippets.

## 3. Accuracy & Performance Benchmark
Evaluated on two generated 25-page synthetic DPRs (`backend/sample/dpr_clean.pdf` and `backend/sample/dpr_with_errors.pdf`):
- **Planted Discrepancies Caught (`E1`-`E6`)**: **6 / 6 (100%)** (`OBS-001` through `OBS-006`, citing pages `2, 5, 8, 11, 14, 17, 18`).
- **False Positives on Clean DPR**: **0 / 0** (`dpr_clean.pdf` returns 0 observations).
- **Automated Test Suite**: `26 / 26` pytest cases passing across ingestion, multi-PDF packages, header aliases, rules `R1`-`R10`, highlighted page PNG rendering, observation exports/fallback, and API endpoints.
- **Latency**: ~7.4 seconds locally on a 25-page PDF (9 table pages, 16 text pages).

## 4. Limitations & Future Work
- **Synthetic test set**: Sample PDFs in this repository use fictional project data (`NH-XX Four-laning, km 0+000 to km 42+500`); proprietary NHAI DPRs are excluded.
- **Layout & OCR coverage**: Non-standard tables or scanned PDFs depend on `tesseract` OCR availability and layout-specific extractors.
- **Drawing/CAD checks**: Currently detects `drawing` pages via text hints and vector counts; future releases can add DXF/DWG and vision parsers for bridge spans, clearances, and GAD dimensions.
- **Storage & auth**: Reports live in an in-memory TTL cache (`REPORT_TTL_SECONDS=3600`); production deployment should add PostgreSQL/object storage and NHAI SSO.
