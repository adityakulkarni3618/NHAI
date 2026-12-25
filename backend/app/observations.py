"""Convert rule findings into structured NHAI review observations and exportable reports."""

from __future__ import annotations

import csv
import io
import os
import re
from typing import Literal

import httpx
from docx import Document
from pydantic import BaseModel, Field

from app.rules.base import EvidenceItem, Finding, Severity

SUGGESTED_ACTIONS: dict[str, str] = {
    "R1": (
        "Reconcile the design traffic (msa) across Chapter 2 (Traffic Survey) and Chapter 4 "
        "(Pavement Design), and re-verify IRC:37 pavement layer thicknesses accordingly."
    ),
    "R2": (
        "Reconcile total project length in Chapter 1 with the Chapter 3 alignment chainage "
        "schedule and Schedule-A corridor limits."
    ),
    "R3": (
        "Update Chapter 5 cross-drainage structure inventory and Chapter 6 BOQ culvert line "
        "items so structure counts match across text, GADs, and estimates."
    ),
    "R4": (
        "Correct the arithmetic computation (Quantity x Unit Rate = Amount) in the Chapter 6 "
        "Bill of Quantities and regenerate dependent cost abstracts."
    ),
    "R5": (
        "Re-sum all BOQ line item amounts and update the BOQ Total and Abstract of Cost "
        "Summary in Chapter 6."
    ),
    "R6": (
        "Furnish the supporting Land Acquisition & R&R cost breakdown table in Chapter 7 to "
        "substantiate the lump-sum provision included in the Chapter 6 Cost Summary."
    ),
    "R7": (
        "Submit the missing DPR chapter(s) or confirm applicability in the DPR compliance "
        "checklist prior to appraisal committee review."
    ),
    "R8": (
        "Verify geometric design exceptions or low-CBR subgrade stabilization measures against "
        "IRC:SP:84 and IRC:37-2018 and record justification in the design report."
    ),
    "R9": (
        "Consolidate or clearly differentiate duplicate BOQ item entries in Chapter 6 so "
        "quantities are not double-counted in the project cost abstract."
    ),
    "R10": (
        "Correct chainage boundaries in Chapter 3 alignment schedules so consecutive sections "
        "connect without unmapped gaps or overlapping stretches."
    ),
}


class Observation(BaseModel):
    obs_id: str
    rule_id: str
    severity: Severity
    chapter: str
    page: int | None = None
    code_reference: str
    finding: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    suggested_action: str
    status: Literal["pending", "accepted", "rejected"] = "pending"
    reviewer_note: str = ""
    polish_mode: Literal["template", "llm", "template_fallback"] = "template"


def _extract_number_tokens(text: str) -> list[str]:
    return re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)


def _numbers_preserved(original: str, rewritten: str) -> bool:
    orig_nums = [t.replace(",", "") for t in _extract_number_tokens(original)]
    new_nums = [t.replace(",", "") for t in _extract_number_tokens(rewritten)]
    return orig_nums == new_nums


def _polish_with_llm(template_text: str) -> tuple[str, bool]:
    """Optionally reword finding text via an OpenAI-compatible API; preserve all numbers."""
    api_key = os.getenv("LLM_API_KEY", "").strip()
    api_url = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions").strip()
    model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()

    if not api_key:
        return template_text, False

    try:
        resp = httpx.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": 0.1,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Rewrite the highway DPR review finding in crisp, formal NHAI "
                            "appraisal language. Do not alter, omit, or add any numbers or units."
                        ),
                    },
                    {"role": "user", "content": template_text},
                ],
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        rewritten = data["choices"][0]["message"]["content"].strip()
        if not rewritten or not _numbers_preserved(template_text, rewritten):
            return template_text, False
        return rewritten, True
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return template_text, False


def build_observations(
    findings: list[Finding],
    llm_polish: bool | None = None,
) -> list[Observation]:
    """Convert deterministic rule findings into formatted NHAI review observations."""
    use_llm = (
        llm_polish
        if llm_polish is not None
        else os.getenv("LLM_POLISH", "false").strip().lower() == "true"
    )

    observations: list[Observation] = []
    for idx, finding in enumerate(findings, start=1):
        obs_id = f"OBS-{idx:03d}"
        primary_page = finding.evidence[0].page if finding.evidence else None
        template_text = f"[{finding.rule_id} | {finding.title}] {finding.message}"
        suggested_action = SUGGESTED_ACTIONS.get(
            finding.rule_id,
            "Review extracted evidence against source DPR schedules and rectify discrepancy.",
        )

        polish_mode: Literal["template", "llm", "template_fallback"] = "template"
        final_text = template_text
        if use_llm:
            polished, ok = _polish_with_llm(template_text)
            if ok:
                final_text = polished
                polish_mode = "llm"
            else:
                polish_mode = "template_fallback"

        observations.append(
            Observation(
                obs_id=obs_id,
                rule_id=finding.rule_id,
                severity=finding.severity,
                chapter=finding.chapter,
                page=primary_page,
                code_reference=finding.code_reference,
                finding=final_text,
                evidence=finding.evidence,
                suggested_action=suggested_action,
                status="pending",
                polish_mode=polish_mode,
            )
        )
    return observations


def export_observations_csv(observations: list[Observation]) -> bytes:
    """Export observations to UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "obs_id",
            "rule_id",
            "severity",
            "chapter",
            "page",
            "code_reference",
            "finding",
            "evidence",
            "suggested_action",
            "status",
            "reviewer_note",
        ]
    )
    for obs in observations:
        evidence_str = " || ".join(
            f"{f'{ev.doc_name} ' if ev.doc_name else ''}p.{ev.page} ({ev.chapter or 'N/A'}): {ev.snippet}"
            for ev in obs.evidence
        )
        writer.writerow(
            [
                obs.obs_id,
                obs.rule_id,
                obs.severity,
                obs.chapter,
                obs.page if obs.page is not None else "",
                obs.code_reference,
                obs.finding,
                evidence_str,
                obs.suggested_action,
                obs.status,
                obs.reviewer_note,
            ]
        )
    return buf.getvalue().encode("utf-8")


def export_observations_docx(
    observations: list[Observation],
    project_title: str = "NHAI DPR Automated Review Observations (DPRGuard)",
) -> bytes:
    """Export observations to a structured DOCX report for NHAI review officers."""
    doc = Document()
    doc.add_heading(project_title, level=1)
    doc.add_paragraph(
        "Notice: All observations below are machine-generated draft findings intended to assist "
        "NHAI Principal/Domain Experts and Appraisal Committees. Every finding is linked to "
        "source evidence and requires human officer verification."
    )

    counts: dict[str, int] = {"Critical": 0, "Major": 0, "Minor": 0, "Advisory": 0}
    for obs in observations:
        counts[obs.severity] = counts.get(obs.severity, 0) + 1

    doc.add_heading("Summary", level=2)
    doc.add_paragraph(
        f"Total Observations: {len(observations)} | "
        f"Critical: {counts['Critical']} | Major: {counts['Major']} | "
        f"Minor: {counts['Minor']} | Advisory: {counts['Advisory']}"
    )

    doc.add_heading("Detailed Review Observations", level=2)
    if not observations:
        doc.add_paragraph("No discrepancies were detected by the automated validation rules.")
    else:
        for obs in observations:
            doc.add_heading(f"{obs.obs_id} | {obs.severity} ({obs.rule_id})", level=3)
            doc.add_paragraph(f"Chapter: {obs.chapter} | Primary Page: {obs.page or 'N/A'}")
            doc.add_paragraph(f"Applicable Reference: {obs.code_reference}")
            doc.add_paragraph(f"Observation: {obs.finding}")
            doc.add_paragraph(f"Suggested Compliance Action: {obs.suggested_action}")
            doc.add_paragraph(f"Review Status: {obs.status}")
            if obs.reviewer_note.strip():
                doc.add_paragraph(f"Officer Remarks: {obs.reviewer_note.strip()}")
            if obs.evidence:
                doc.add_paragraph("Supporting Evidence:")
                for ev in obs.evidence:
                    doc_prefix = f"{ev.doc_name} | " if ev.doc_name else ""
                    doc.add_paragraph(
                        f"{doc_prefix}Page {ev.page or 'N/A'} ({ev.chapter or 'N/A'}): {ev.snippet}",
                        style="List Bullet",
                    )

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
