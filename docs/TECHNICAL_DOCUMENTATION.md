# DPRGuard — Technical Documentation

## 1. Solution Architecture

```mermaid
flowchart LR
    U[NHAI Reviewing Officer / Browser] -->|Upload PDF <= 25 MB| FE[Next.js Reviewer Dashboard]
    FE -->|POST /analyze| API[FastAPI Backend]
    API --> ING[1. Ingestion & Page Classifier\nPyMuPDF + pdfplumber + OCR fallback]
    ING --> SEG[2. Chapter Segmenter\nHeading Match -> Chapter 1..7]
    SEG --> EXT[3. Structured Extractor\nRegex + Table Parser -> ProjectRecord]
    EXT --> VAL[4. Deterministic Rule Engine\nR1..R7 + YAML Checklist]
    VAL --> OBS[5. Observation Generator\nTemplates + Optional Number-Guarded LLM Polish]
    OBS --> EXP[6. Report Exporters\nCSV & DOCX via python-docx]
    EXP -->|GET /report/id.csv & .docx| FE
```

## 2. Module Breakdown & Validation Logic

### 2.1 Ingestion (`backend/app/ingest.py`)
- Opens PDF bytes via `pymupdf` (`fitz`) and `pdfplumber`.
- Extracts per-page text and normalized tables.
- Flags pages with text length `< 40` characters as `is_scanned=True`.
- Attempts OCR via `pytesseract` only if installed and available; otherwise records `ocr_status="ocr_unavailable"` and continues without failing.
- Classifies each page as `text`, `table`, `scanned`, or `drawing` (detecting drawing keywords and high vector-path density).
- Segments pages into chapters (`Cover / Front Matter`, `Chapter 1`..`Chapter 7`) by matching top-of-page chapter headings.

### 2.2 Structured Extraction (`backend/app/extract.py`)
Every extracted field is wrapped in `ExtractedValue`:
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
Key design rules:
- Missing fields return `value: null, confidence: 0.0` (never inferred or guessed).
- `design_traffic_msa` collects **all** unique `(page, value)` occurrences across the entire DPR so cross-chapter mismatches are surfaced.

### 2.3 Validation Rules (`backend/app/rules/checks.py`)

| Rule ID | Title | Severity | Reference Standard | Logic & Tolerance |
|---|---|---|---|---|
| `R1` | Design Traffic Consistency Across Chapters | `Critical` | IRC:37-2018 Cl. 4.4 / MoRTH DPR Guidelines | Compares all extracted `design_traffic_msa` values across chapters; flags if distinct values disagree. |
| `R2` | Project Length vs Chainage Schedule Sum | `Critical` | IRC:SP:84 / NHAI Schedule-A | Compares `project_length_km` against sum of `chainage_sections` (`> 0.5%` relative difference flags). |
| `R3` | Culvert Count Consistency (Structures vs BOQ) | `Major` | IRC:SP:13 / MoRTH BOQ Reconciliation | Compares `culvert_count_report` (Ch. 5) vs `culvert_count_boq` (Ch. 6). |
| `R4` | BOQ Line Arithmetic Verification | `Critical` | NHAI Works Manual | Verifies `abs(qty * rate - amount) <= 1.0` INR for every BOQ row. |
| `R5` | BOQ Total Reconciliation | `Critical` | NHAI Cost Estimate Integrity | Verifies `abs(boq_total - sum(line.amount)) <= 1.0` INR. |
| `R6` | Cross-Reference Cost Completeness | `Major` | NHAI Model DPR Checklist | Flags if Land Acquisition cost appears in Ch. 6 Cost Summary (`185.00 Cr`) but is missing or mismatched in Ch. 7. |
| `R7` | Required DPR Chapters Completeness | `Major` | NHAI Standard DPR Format | Verifies all chapters listed in `required_chapters.yaml` (`Chapter 1`..`Chapter 7`) are present. |

All rules return `([], "not enough data: ...")` when prerequisite fields are null, guaranteeing zero crashes on partial documents.

### 2.4 Observation Generator & Exports (`backend/app/observations.py`)
- Converts `Finding` items into `OBS-001`..`OBS-NNN` with `status="pending"`.
- Uses deterministic per-rule templates by default (`LLM_POLISH=false`).
- If `LLM_POLISH=true`, calls an OpenAI-compatible API only for prose rewording and enforces `_numbers_preserved(original, rewritten)`. Any HTTP error or numeric alteration automatically falls back to the template (`polish_mode="template_fallback"`).
- Exports UTF-8 CSV and formatted DOCX (`python-docx`) clearly marked as machine-generated draft observations requiring human officer sign-off.

## 3. Performance & Accuracy Assessment (Synthetic Benchmark)
Tested on two generated 25-page synthetic DPR packages (`backend/sample/dpr_clean.pdf` and `backend/sample/dpr_with_errors.pdf`):
- **Discrepancy Recall (Planted Errors E1–E6)**: **6 / 6 (100%)** detected (`OBS-001` through `OBS-006`) with exact page citations (`p.2, p.5, p.8, p.11, p.14, p.17, p.18`).
- **False Positives on Clean DPR**: **0 / 0** (`dpr_clean.pdf` produces 0 observations).
- **Automated Test Suite**: `17 / 17` pytest unit & API tests passing (`test_sample_dpr`, `test_ingest`, `test_extract`, `test_rules`, `test_observations`, `test_analyze_api`, `test_health`).
- **End-to-End Processing Latency**: ~7.4 seconds locally on a 25-page PDF with 9 table pages and 16 text pages.

## 4. Limitations & Potential for Further Development
- **Synthetic test corpus**: All sample PDFs and test figures in this repository are fictional (`NH-XX Four-laning, km 0+000 to km 42+500`); no proprietary NHAI DPR data is stored or committed.
- **Format sensitivity**: Current extractors rely on deterministic regex and `pdfplumber` table headers tailored to structured DPR layouts; arbitrary scanned/handwritten tables require OCR (`tesseract`) and layout-aware VLM/table-transformer adapters.
- **CAD / GAD Computer Vision**: Current page classification flags `drawing` pages by vector density and keywords; future work integrates vision models / DXF-DWG parsers to extract bridge span lengths, skew angles, and abutment clearances directly from GADs.
- **Persistence**: The prototype stores generated reports in memory with a configurable TTL (`REPORT_TTL_SECONDS=3600`); production deployment should back reports with PostgreSQL/S3 and NHAI SSO/RBAC.
