# DPRGuard — Concept Note (NHAI Innovation Hackathon 8.0)

## 1. Problem Understanding
Detailed Project Reports (DPRs) for National Highway projects span thousands of pages across narrative reports, geometric design tables, traffic surveys, Bills of Quantities (BOQs), cost abstracts, General Arrangement Drawings (GADs), and land acquisition schedules. Manual appraisal faces four structural bottlenecks:

1. **Sample-based review**: Reviewing teams cannot exhaustively check every BOQ line, chainage segment, and cross-chapter reference under tight appraisal schedules.
2. **Reviewer variance**: Depth and consistency of observations depend heavily on individual officer workload and experience.
3. **Evolving technical references**: Checking compliance against IRC Codes, MoRTH Specifications, and NHAI circulars requires cross-referencing multiple documents simultaneously.
4. **Late discovery of arithmetic & schedule mismatches**: Discrepancies between design traffic, structure counts, chainages, and BOQ quantities often surface during tender evaluation or execution.

## 2. Proposed Solution: DPRGuard
**DPRGuard** is a deterministic-first, evidence-linked DPR review and validation assistant designed specifically to support NHAI Principal/Domain Experts and Appraisal Committees.

Unlike a generic document chatbot that summarizes text without guarantees, DPRGuard separates **exact numerical verification** from **language presentation**:
- **Deterministic Extraction & Rule Engine**: Uses PDF layout/table parsing and regex extractors to capture structured project parameters with exact `(page, chapter, source_text_snippet, confidence)` provenance, never guessing missing fields (`null` with `confidence = 0`).
- **Evidence-Linked Validation**: Executes auditable consistency, arithmetic, and completeness rules (`R1`–`R7`), attaching page numbers, extracted snippets, and applicable IRC/MoRTH/NHAI references to every finding.
- **Official NHAI Severity Classification**: Categorizes observations into `Critical` (affecting approval), `Major`, `Minor`, and `Advisory`, paired with suggested compliance actions.
- **Human-in-the-Loop Safeguard**: Every finding enters as `pending` for officer review (`Accept`, `Edit Text`, `Reject`) and exports directly to structured CSV and DOCX appraisal reports.

## 3. Methodology & 8-Layer Architecture
1. **Document Ingestion**: Reads PDF streams via PyMuPDF and extracts grid tables via `pdfplumber`, classifying pages as `text`, `table`, `scanned`, or `drawing` (with safe OCR fallback when `pytesseract` is configured).
2. **Chapter Segmentation**: Maps every page to its corresponding DPR chapter (`Chapter 1`–`Chapter 7`) via heading recognition.
3. **Structured Evidence Extraction**: Builds a typed `ProjectRecord` (`pydantic`) capturing all occurrences of cross-referenced parameters (e.g., all design traffic values across chapters rather than overwriting with the first match).
4. **Standards & Checklist Knowledge Base**: Externalized YAML checklist (`required_chapters.yaml`) and rule metadata linking checks to IRC:37, IRC:SP:84, IRC:SP:13, MoRTH Specifications, and NHAI DPR guidelines.
5. **Deterministic Validation Engine**: Evaluates rules `R1`–`R7` with tolerance bounds (e.g., 0.5% chainage tolerance, INR 1 rounding tolerance on BOQ lines) and safe null-handling.
6. **Review Observation Generator**: Converts raw findings into structured `OBS-001...` observations using deterministic templates (with optional, number-preserving `LLM_POLISH` mode that automatically falls back to templates on failure or numeric drift).
7. **API & Report Export**: Exposes `/analyze`, `/analyze-sample/{variant}`, `/report/{id}.csv`, and `/report/{id}.docx` with strict 25 MB / PDF-only validation and zero document-content logging.
8. **Reviewer Dashboard**: Next.js web workbench for drag-and-drop PDF upload, severity filtering, side-by-side evidence inspection, officer sign-off, and CSV/DOCX export.

## 4. Differentiation from General-Purpose AI Tools
- **Zero-hallucination numerical checks**: Arithmetic (`Qty x Rate == Amount`, `BOQ Total == sum(lines)`) and cross-chapter checks are executed in deterministic Python code, not delegated to probabilistic LLM math.
- **Full traceability**: Every observation cites exact source page numbers, chapters, verbatim snippets, and applicable IRC/MoRTH clauses.
- **On-premise & air-gapped ready**: Runs completely offline with `LLM_POLISH=false` and zero external API calls, suitable for sensitive NHAI DPR submissions.

## 5. Technology Stack
- **Backend**: Python 3.12, FastAPI, Uvicorn, Pydantic, PyMuPDF (`pymupdf`), `pdfplumber`, `PyYAML`, `python-docx`, `reportlab`, `pytest`, `ruff`.
- **Frontend**: Next.js 15 (App Router), TypeScript, React 19, Tailwind CSS v4.
- **Deployment**: Render (backend), Vercel (frontend), or Docker / on-premise NIC/NHAI server.
