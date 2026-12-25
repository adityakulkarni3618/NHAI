# DPRGuard: Concept Note (NHAI Innovation Hackathon 8.0)

## 1. Problem Context
National Highway Detailed Project Reports (DPRs) often span thousands of pages across main reports, traffic surveys, geometric schedules, Bills of Quantities (BOQs), cost abstracts, General Arrangement Drawings (GADs), and land acquisition plans. Reviewing them manually creates four recurring problems:

1. **Sample-based checking**: Tight appraisal timelines prevent officers from verifying every BOQ row, chainage section, and cross-chapter figure.
2. **Inconsistency across reviews**: Observation depth varies depending on reviewer workload and domain background.
3. **Manual standards lookup**: Checking geometric and pavement parameters against IRC Codes, MoRTH Specifications, and NHAI circulars takes significant manual effort.
4. **Late error discovery**: Arithmetic mistakes, missing schedule items, and cross-chapter mismatches frequently surface only during tendering or construction.

## 2. Proposed Solution: DPRGuard
**DPRGuard** is an automated DPR review and validation assistant built to support NHAI Principal/Domain Experts and Appraisal Committees.

Rather than acting as an open-ended document chatbot, DPRGuard splits **numerical verification** from **report drafting**:
- **Deterministic Extraction**: Parses PDF text and tables into typed fields (`ProjectRecord`) with exact `(page, chapter, source_text_snippet, confidence)` metadata. Unfound fields stay `null` with `confidence = 0.0`.
- **Rule-Based Validation**: Runs auditable consistency, arithmetic, and standards checks (`R1`-`R10`), attaching page citations, extracted snippets, and IRC/MoRTH references to every finding.
- **NHAI Severity Tiers**: Classifies observations as `Critical`, `Major`, `Minor`, or `Advisory` with suggested compliance actions.
- **Officer Sign-Off**: Every observation starts as `pending` in the workbench so the reviewing officer can `Accept`, `Edit`, `Reject`, or annotate findings before exporting CSV or DOCX reports.

## 3. Pipeline Architecture
1. **Ingestion (`ingest.py`)**: Reads PDF bytes via PyMuPDF and extracts tables via `pdfplumber`, tagging pages as `text`, `table`, `scanned`, or `drawing` with optional `pytesseract` OCR fallback and highlighted evidence page previews.
2. **Chapter Segmentation (`ingest.py`)**: Maps pages to chapters (`Chapter 1`-`Chapter 7`) by heading detection.
3. **Structured Extraction (`extract.py`)**: Extracts project length, all cross-chapter design traffic values, subgrade CBR, geometric speed and lane width, chainage sections, culvert counts, BOQ line items, and land acquisition costs.
4. **Standards Checklist (`required_chapters.yaml`)**: Externalizes required DPR chapters and links rules to IRC:37, IRC:SP:84, IRC:SP:13, MoRTH Specifications, and NHAI guidelines.
5. **Validation Engine (`rules/checks.py`)**: Evaluates `R1`-`R10` with practical engineering tolerances (0.5% on chainage sum, INR 1 on BOQ rounding, 0.01 km on chainage continuity) and safe skipping when fields are absent.
6. **Observation Generator (`observations.py`)**: Formats `OBS-001...` items using deterministic templates, with an optional `LLM_POLISH` flag that falls back to templates if the API fails or alters any number.
7. **API & Exports (`main.py`)**: Serves `/rules`, `/analyze`, `/analyze-package`, `/analyze-sample/{variant}`, `/report/{id}.csv`, `/report/{id}.docx`, `/report/{id}/page/{page_no}.png`, and `/export/docx` with a 25 MB PDF-only upload cap and no document logging.
8. **Reviewer Dashboard (`frontend/`)**: Next.js interface for single/multi-PDF upload, severity/status filtering, highlighted source page inspection, BOQ/chainage audit tables, officer review decisions, and CSV/DOCX downloads.

## 4. Key Advantages Over Generic AI Tools
- **Reliable arithmetic**: BOQ multiplications (`Qty x Rate == Amount`), BOQ totals, and chainage sums run in deterministic Python code instead of LLM token prediction.
- **Full traceability**: Every finding links to the exact DPR page, chapter, verbatim snippet, and technical standard.
- **Offline deployment**: Works with `LLM_POLISH=false` and zero external API calls, suitable for internal NIC/NHAI environments.

## 5. Technology Stack
- **Backend**: Python 3.12, FastAPI, Uvicorn, Pydantic, PyMuPDF, `pdfplumber`, `PyYAML`, `python-docx`, `reportlab`, `pytest`, `ruff`.
- **Frontend**: Next.js 15 (App Router), TypeScript, React 19, Tailwind CSS v4.
- **Hosting**: Render (backend) and Vercel (frontend), or Docker / on-premise servers.
