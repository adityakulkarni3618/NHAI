"""Deterministic validation rules R1-R10 for highway DPR consistency and completeness."""

from __future__ import annotations

import itertools
from pathlib import Path

import yaml

from app.extract import ExtractedValue, ProjectRecord
from app.rules.base import EvidenceItem, Finding, Rule, register_rule


def _ev(item: ExtractedValue) -> EvidenceItem:
    return EvidenceItem(
        page=item.page,
        doc_name=item.doc_name,
        chapter=item.chapter,
        snippet=item.source_text_snippet,
    )

REQUIRED_CHAPTERS_PATH = Path(__file__).resolve().parent / "required_chapters.yaml"


def _load_required_chapters() -> list[str]:
    data = yaml.safe_load(REQUIRED_CHAPTERS_PATH.read_text(encoding="utf-8")) or {}
    chapters = data.get("required_chapters", [])
    return [str(c) for c in chapters]


def _as_float(val: object) -> float | None:
    if isinstance(val, (int, float)):
        return float(val)
    return None


@register_rule
class TrafficConsistencyRule(Rule):
    id = "R1"
    title = "Design Traffic Consistency Across Chapters"
    severity = "Critical"
    code_reference = "IRC:37-2018 Cl. 4.4 / MoRTH DPR Guidelines"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        valid = [
            ev
            for ev in record.design_traffic_msa
            if _as_float(ev.value) is not None
        ]
        if len(valid) < 2:
            return [], "not enough data: fewer than 2 design traffic occurrences found"

        distinct_vals = sorted({round(float(ev.value), 3) for ev in valid if ev.value is not None})
        if len(distinct_vals) <= 1:
            return [], None

        summary_parts = [
            f"{ev.value} {ev.unit} ({ev.chapter or 'Unknown'}, p.{ev.page})"
            for ev in valid
        ]
        evidence = [_ev(ev) for ev in valid]
        chapters = ", ".join(dict.fromkeys(ev.chapter or "Unknown" for ev in valid))
        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                code_reference=self.code_reference,
                chapter=chapters,
                message=(
                    f"Design traffic mismatch across chapters: {'; '.join(summary_parts)}."
                ),
                evidence=evidence,
            )
        ], None


@register_rule
class ChainageLengthRule(Rule):
    id = "R2"
    title = "Project Length vs Chainage Schedule Sum"
    severity = "Critical"
    code_reference = "IRC:SP:84 / NHAI Schedule-A Alignment Consistency"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        proj_len = _as_float(record.project_length_km.value)
        section_lengths = [
            _as_float(sec.length_km.value)
            for sec in record.chainage_sections
        ]
        valid_lengths = [v for v in section_lengths if v is not None]
        if proj_len is None or proj_len <= 0 or not valid_lengths:
            return [], "not enough data: project length or chainage sections missing"

        chainage_sum = round(sum(valid_lengths), 4)
        rel_diff = abs(proj_len - chainage_sum) / proj_len
        if rel_diff <= 0.005:
            return [], None

        evidence = [_ev(record.project_length_km)]
        for sec in record.chainage_sections:
            evidence.append(_ev(sec.length_km))
        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                code_reference=self.code_reference,
                chapter="Chapter 1: Project Summary / Chapter 3: Geometric Design",
                message=(
                    f"Declared project length is {proj_len:.2f} km (p.{record.project_length_km.page}), "
                    f"but Chapter 3 chainage sections sum to {chainage_sum:.2f} km "
                    f"(difference {abs(proj_len - chainage_sum):.2f} km, {rel_diff * 100:.2f}% > 0.5% tolerance)."
                ),
                evidence=evidence,
            )
        ], None


@register_rule
class CulvertCountRule(Rule):
    id = "R3"
    title = "Culvert Count Consistency (Structures Report vs BOQ)"
    severity = "Major"
    code_reference = "IRC:SP:13 / MoRTH BOQ Schedule Reconciliation"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        rep_val = _as_float(record.culvert_count_report.value)
        boq_val = _as_float(record.culvert_count_boq.value)
        if rep_val is None or boq_val is None:
            return [], "not enough data: culvert count missing in Structures report or BOQ"

        if round(rep_val) == round(boq_val):
            return [], None

        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                code_reference=self.code_reference,
                chapter="Chapter 5: Structures / Chapter 6: BOQ & Cost",
                message=(
                    f"Culvert count mismatch: Structures chapter reports {round(rep_val)} nos "
                    f"(p.{record.culvert_count_report.page}), whereas BOQ bills "
                    f"{round(boq_val)} nos (p.{record.culvert_count_boq.page})."
                ),
                evidence=[
                    _ev(record.culvert_count_report),
                    _ev(record.culvert_count_boq),
                ],
            )
        ], None


@register_rule
class BoqLineArithmeticRule(Rule):
    id = "R4"
    title = "BOQ Line Arithmetic Verification (Qty x Rate == Amount)"
    severity = "Critical"
    code_reference = "NHAI Works Manual / Financial Estimate Verification"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        if not record.boq_lines:
            return [], "not enough data: no BOQ lines extracted"

        findings: list[Finding] = []
        for line in record.boq_lines:
            qty = _as_float(line.qty.value)
            rate = _as_float(line.rate.value)
            amt = _as_float(line.amount.value)
            if qty is None or rate is None or amt is None:
                continue
            expected = qty * rate
            if abs(expected - amt) > 1.0:
                findings.append(
                    Finding(
                        rule_id=self.id,
                        title=self.title,
                        severity=self.severity,
                        code_reference=self.code_reference,
                        chapter=line.item.chapter or "Chapter 6: BOQ & Cost",
                        message=(
                            f"BOQ arithmetic error in '{line.item.value}' (p.{line.item.page}): "
                            f"{qty:,.0f} x {rate:,.0f} = {expected:,.0f} INR, "
                            f"but stated amount is {amt:,.0f} INR."
                        ),
                        evidence=[_ev(line.item)],
                    )
                )
        return findings, None


@register_rule
class BoqTotalRule(Rule):
    id = "R5"
    title = "BOQ Total Reconciliation Against Sum of Line Amounts"
    severity = "Critical"
    code_reference = "NHAI Cost Estimate & Abstract Arithmetic Integrity"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        boq_total = _as_float(record.boq_total.value)
        line_amounts = [
            _as_float(line.amount.value)
            for line in record.boq_lines
        ]
        valid_amounts = [a for a in line_amounts if a is not None]
        if boq_total is None or not valid_amounts:
            return [], "not enough data: BOQ total or BOQ lines missing"

        line_sum = sum(valid_amounts)
        if abs(boq_total - line_sum) <= 1.0:
            return [], None

        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                code_reference=self.code_reference,
                chapter=record.boq_total.chapter or "Chapter 6: BOQ & Cost",
                message=(
                    f"BOQ Total mismatch on p.{record.boq_total.page}: stated BOQ Total is "
                    f"{boq_total:,.0f} INR, while sum of extracted line amounts is "
                    f"{line_sum:,.0f} INR (difference {abs(boq_total - line_sum):,.0f} INR)."
                ),
                evidence=[_ev(record.boq_total)],
            )
        ], None


@register_rule
class CrossReferenceLandCostRule(Rule):
    id = "R6"
    title = "Cross-Reference Completeness (Cost Summary vs Land Acquisition Chapter)"
    severity = "Major"
    code_reference = "NHAI Model DPR Checklist (Land Acquisition & R&R Schedule)"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        summary_val = _as_float(record.land_cost_in_summary.value)
        ch7_val = _as_float(record.land_cost_in_chapter7.value)

        if summary_val is None and ch7_val is None:
            return [], "not enough data: land acquisition cost absent in both summary and Chapter 7"

        if summary_val is not None and ch7_val is None:
            return [
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference=self.code_reference,
                    chapter="Chapter 6: BOQ & Cost / Chapter 7: Land Acquisition",
                    message=(
                        f"Cross-reference gap: Cost Summary includes Land Acquisition & R&R Cost of "
                        f"{summary_val:.2f} {record.land_cost_in_summary.unit} "
                        f"(p.{record.land_cost_in_summary.page}), but supporting cost line is "
                        "missing in Chapter 7 (Land Acquisition)."
                    ),
                    evidence=[_ev(record.land_cost_in_summary)],
                )
            ], None

        if summary_val is not None and ch7_val is not None and abs(summary_val - ch7_val) > 0.1:
            return [
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference=self.code_reference,
                    chapter="Chapter 6: BOQ & Cost / Chapter 7: Land Acquisition",
                    message=(
                        f"Land Acquisition cost mismatch: Cost Summary states {summary_val:.2f} "
                        f"(p.{record.land_cost_in_summary.page}) vs Chapter 7 states {ch7_val:.2f} "
                        f"(p.{record.land_cost_in_chapter7.page})."
                    ),
                    evidence=[
                        _ev(record.land_cost_in_summary),
                        _ev(record.land_cost_in_chapter7),
                    ],
                )
            ], None

        return [], None


@register_rule
class RequiredChaptersRule(Rule):
    id = "R7"
    title = "Required DPR Chapters Completeness"
    severity = "Major"
    code_reference = "NHAI Standard DPR Submission Structure"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        if not record.chapters_present:
            return [], "not enough data: no chapter structure detected"

        required = _load_required_chapters()
        present_joined = " | ".join(record.chapters_present).lower()
        missing = [ch for ch in required if ch.lower() not in present_joined]
        if not missing:
            return [], None

        return [
            Finding(
                rule_id=self.id,
                title=self.title,
                severity=self.severity,
                code_reference=self.code_reference,
                chapter="Document Structure",
                message=f"Missing required DPR chapters: {', '.join(missing)}.",
                evidence=[
                    EvidenceItem(
                        page=1,
                        chapter="Document Structure",
                        snippet=f"Detected chapters: {', '.join(record.chapters_present)}",
                    )
                ],
            )
        ], None


@register_rule
class TechnicalStandardsRule(Rule):
    id = "R8"
    title = "IRC Geometric & Subgrade Threshold Check"
    severity = "Minor"
    code_reference = "IRC:SP:84 Cl. 2.2, 2.5 / IRC:37-2018"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        speed = _as_float(record.design_speed_kmph.value)
        lane_width = _as_float(record.lane_width_m.value)
        cbr = _as_float(record.subgrade_cbr.value)

        if speed is None and lane_width is None and cbr is None:
            return [], "not enough data: geometric and subgrade parameters missing"

        findings: list[Finding] = []
        if speed is not None and speed < 100.0:
            findings.append(
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference="IRC:SP:84 Cl. 2.2 (Ruling Design Speed)",
                    chapter=record.design_speed_kmph.chapter or "Chapter 3: Geometric Design",
                    message=(
                        f"Design speed {speed:.0f} km/h (p.{record.design_speed_kmph.page}) is "
                        "below the 100 km/h ruling speed for 4-lane National Highways in plain terrain."
                    ),
                    evidence=[_ev(record.design_speed_kmph)],
                )
            )

        if lane_width is not None and lane_width < 3.5:
            findings.append(
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference="IRC:SP:84 Cl. 2.5 (Lane Width)",
                    chapter=record.lane_width_m.chapter or "Chapter 3: Geometric Design",
                    message=(
                        f"Lane width {lane_width:.2f} m (p.{record.lane_width_m.page}) is "
                        "below the standard 3.50 m requirement."
                    ),
                    evidence=[_ev(record.lane_width_m)],
                )
            )

        if cbr is not None and cbr < 5.0:
            findings.append(
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference="IRC:37-2018 (Effective Subgrade CBR)",
                    chapter=record.subgrade_cbr.chapter or "Chapter 4: Pavement Design",
                    message=(
                        f"Design subgrade CBR {cbr:.1f}% (p.{record.subgrade_cbr.page}) is below 5%; "
                        "verify subgrade stabilization or capping layer design."
                    ),
                    evidence=[_ev(record.subgrade_cbr)],
                )
            )

        return findings, None


@register_rule
class BoqDuplicateItemsRule(Rule):
    id = "R9"
    title = "Duplicate BOQ Line Item Detection"
    severity = "Major"
    code_reference = "NHAI Works Manual / BOQ De-duplication Check"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        if len(record.boq_lines) < 2:
            return [], "not enough data: fewer than 2 BOQ lines extracted"

        grouped: dict[str, list[ExtractedValue]] = {}
        for line in record.boq_lines:
            name = str(line.item.value or "").strip()
            if not name:
                continue
            norm = " ".join(name.lower().split())
            grouped.setdefault(norm, []).append(line.item)

        findings: list[Finding] = []
        for items in grouped.values():
            if len(items) < 2:
                continue
            pages = ", ".join(f"p.{item.page}" for item in items if item.page is not None)
            findings.append(
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference=self.code_reference,
                    chapter=items[0].chapter or "Chapter 6: BOQ & Cost",
                    message=(
                        f"Duplicate BOQ item '{items[0].value}' appears {len(items)} times "
                        f"({pages}); verify whether quantity is double-counted."
                    ),
                    evidence=[_ev(item) for item in items],
                )
            )
        return findings, None


@register_rule
class ChainageContinuityRule(Rule):
    id = "R10"
    title = "Chainage Schedule Gap & Overlap Check"
    severity = "Major"
    code_reference = "IRC:SP:84 / NHAI Schedule-A Corridor Continuity"

    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        valid_secs = [
            s
            for s in record.chainage_sections
            if _as_float(s.from_km.value) is not None and _as_float(s.to_km.value) is not None
        ]
        if len(valid_secs) < 2:
            return [], "not enough data: fewer than 2 chainage sections with start/end bounds"

        ordered = sorted(valid_secs, key=lambda s: float(s.from_km.value))  # type: ignore[arg-type]
        findings: list[Finding] = []
        for prev_sec, curr_sec in itertools.pairwise(ordered):
            prev_to = float(prev_sec.to_km.value)  # type: ignore[arg-type]
            curr_from = float(curr_sec.from_km.value)  # type: ignore[arg-type]
            diff = curr_from - prev_to
            if abs(diff) <= 0.01:
                continue

            kind = "gap" if diff > 0 else "overlap"
            findings.append(
                Finding(
                    rule_id=self.id,
                    title=self.title,
                    severity=self.severity,
                    code_reference=self.code_reference,
                    chapter=curr_sec.from_km.chapter or "Chapter 3: Geometric Design",
                    message=(
                        f"Chainage {kind} of {abs(diff):.3f} km between {prev_sec.section_id.value} "
                        f"(ends km {prev_to:.3f}) and {curr_sec.section_id.value} "
                        f"(starts km {curr_from:.3f})."
                    ),
                    evidence=[_ev(prev_sec.to_km), _ev(curr_sec.from_km)],
                )
            )
        return findings, None
