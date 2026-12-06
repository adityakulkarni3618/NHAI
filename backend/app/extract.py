"""Deterministic regex and table-based extraction with page-level evidence."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from app.ingest import IngestResult, Page


class ExtractedValue(BaseModel):
    value: float | int | str | None = None
    unit: str = ""
    page: int | None = None
    chapter: str | None = None
    source_text_snippet: str = ""
    confidence: float = 0.0


class ChainageSection(BaseModel):
    section_id: ExtractedValue
    from_km: ExtractedValue
    to_km: ExtractedValue
    length_km: ExtractedValue


class BoqLine(BaseModel):
    item: ExtractedValue
    qty: ExtractedValue
    unit: ExtractedValue
    rate: ExtractedValue
    amount: ExtractedValue


class ProjectRecord(BaseModel):
    project_length_km: ExtractedValue = Field(default_factory=ExtractedValue)
    design_traffic_msa: list[ExtractedValue] = Field(default_factory=list)
    subgrade_cbr: ExtractedValue = Field(default_factory=ExtractedValue)
    culvert_count_report: ExtractedValue = Field(default_factory=ExtractedValue)
    culvert_count_boq: ExtractedValue = Field(default_factory=ExtractedValue)
    chainage_sections: list[ChainageSection] = Field(default_factory=list)
    boq_lines: list[BoqLine] = Field(default_factory=list)
    boq_total: ExtractedValue = Field(default_factory=ExtractedValue)
    land_cost_in_summary: ExtractedValue = Field(default_factory=ExtractedValue)
    land_cost_in_chapter7: ExtractedValue = Field(default_factory=ExtractedValue)
    design_speed_kmph: ExtractedValue = Field(default_factory=ExtractedValue)
    lane_width_m: ExtractedValue = Field(default_factory=ExtractedValue)
    chapters_present: list[str] = Field(default_factory=list)


def _null_val() -> ExtractedValue:
    return ExtractedValue(
        value=None,
        unit="",
        page=None,
        chapter=None,
        source_text_snippet="",
        confidence=0.0,
    )


def _parse_number(raw: str) -> float | None:
    cleaned = re.sub(r"[,\s]", "", raw)
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _parse_chainage_km(raw: str) -> float | None:
    match = re.search(r"(?:km\s*)?(\d+)\s*\+\s*(\d+)", raw, re.IGNORECASE)
    if match:
        km_part = int(match.group(1))
        m_part = int(match.group(2))
        return round(km_part + m_part / 1000.0, 4)
    return _parse_number(raw)


def _snippet(text: str, start: int, end: int, radius: int = 45) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    return re.sub(r"\s+", " ", text[lo:hi]).strip()


def _extract_project_length(pages: list[Page]) -> ExtractedValue:
    pattern = re.compile(r"(?:Total\s+)?Project\s+Length\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*km", re.IGNORECASE)
    for page in pages:
        for table in page.tables:
            for row in table:
                if row and "project length" in row[0].lower() and len(row) >= 2:
                    num = _parse_number(row[1])
                    if num is not None:
                        return ExtractedValue(
                            value=num,
                            unit="km",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=" | ".join(row),
                            confidence=0.98,
                        )
        m = pattern.search(page.text)
        if m:
            return ExtractedValue(
                value=float(m.group(1)),
                unit="km",
                page=page.page_no,
                chapter=page.chapter,
                source_text_snippet=_snippet(page.text, m.start(), m.end()),
                confidence=0.95,
            )
    return _null_val()


def _extract_design_traffic_all(pages: list[Page]) -> list[ExtractedValue]:
    results: list[ExtractedValue] = []
    seen: set[tuple[int, float]] = set()
    pattern = re.compile(r"Design\s+Traffic\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*msa", re.IGNORECASE)

    for page in pages:
        for table in page.tables:
            if not table:
                continue
            headers = [h.lower() for h in table[0]]
            # Table with column "Design Traffic (msa)"
            traffic_col = next(
                (i for i, h in enumerate(headers) if "design traffic" in h),
                None,
            )
            if traffic_col is not None:
                for row in table[1:]:
                    if traffic_col < len(row):
                        num = _parse_number(row[traffic_col])
                        if num is not None and (page.page_no, num) not in seen:
                            seen.add((page.page_no, num))
                            results.append(
                                ExtractedValue(
                                    value=num,
                                    unit="msa",
                                    page=page.page_no,
                                    chapter=page.chapter,
                                    source_text_snippet=" | ".join(row),
                                    confidence=0.97,
                                )
                            )
            # Key-value parameter table
            for row in table[1:]:
                if row and "design traffic" in row[0].lower() and len(row) >= 2:
                    num = _parse_number(row[1])
                    if num is not None and "msa" in row[1].lower() and (page.page_no, num) not in seen:
                        seen.add((page.page_no, num))
                        results.append(
                            ExtractedValue(
                                value=num,
                                unit="msa",
                                page=page.page_no,
                                chapter=page.chapter,
                                source_text_snippet=" | ".join(row),
                                confidence=0.97,
                            )
                        )

        for m in pattern.finditer(page.text):
            num = float(m.group(1))
            if (page.page_no, num) not in seen:
                seen.add((page.page_no, num))
                results.append(
                    ExtractedValue(
                        value=num,
                        unit="msa",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=_snippet(page.text, m.start(), m.end()),
                        confidence=0.95,
                    )
                )

    return results


def _extract_subgrade_cbr(pages: list[Page]) -> ExtractedValue:
    pattern = re.compile(r"(?:Design\s+)?Subgrade\s+CBR\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
    for page in pages:
        for table in page.tables:
            for row in table:
                if row and "subgrade cbr" in row[0].lower() and len(row) >= 2:
                    num = _parse_number(row[1])
                    if num is not None:
                        return ExtractedValue(
                            value=num,
                            unit="%",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=" | ".join(row),
                            confidence=0.97,
                        )
        m = pattern.search(page.text)
        if m:
            return ExtractedValue(
                value=float(m.group(1)),
                unit="%",
                page=page.page_no,
                chapter=page.chapter,
                source_text_snippet=_snippet(page.text, m.start(), m.end()),
                confidence=0.95,
            )
    return _null_val()


def _extract_culvert_count_report(pages: list[Page]) -> ExtractedValue:
    pattern = re.compile(r"Total\s+Culverts\s*[:\-]?\s*(\d+)", re.IGNORECASE)
    for page in pages:
        if "chapter 6" in page.chapter.lower() or "boq" in page.chapter.lower():
            continue
        for table in page.tables:
            for row in table:
                if row and "culvert" in row[0].lower() and len(row) >= 2:
                    num = _parse_number(row[1])
                    if num is not None:
                        return ExtractedValue(
                            value=int(num),
                            unit="nos",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=" | ".join(row),
                            confidence=0.97,
                        )
        m = pattern.search(page.text)
        if m:
            return ExtractedValue(
                value=int(m.group(1)),
                unit="nos",
                page=page.page_no,
                chapter=page.chapter,
                source_text_snippet=_snippet(page.text, m.start(), m.end()),
                confidence=0.95,
            )
    return _null_val()


def _extract_chainage_sections(pages: list[Page]) -> list[ChainageSection]:
    sections: list[ChainageSection] = []
    for page in pages:
        for table in page.tables:
            if len(table) < 2:
                continue
            headers = [h.lower() for h in table[0]]
            has_from = any("from" in h and "chainage" in h for h in headers)
            has_to = any("to" in h and "chainage" in h for h in headers)
            has_len = any("length" in h for h in headers)
            if not (has_from and has_to and has_len):
                continue

            sec_col = next((i for i, h in enumerate(headers) if "section" in h and "id" in h), 0)
            from_col = next(i for i, h in enumerate(headers) if "from" in h and "chainage" in h)
            to_col = next(i for i, h in enumerate(headers) if "to" in h and "chainage" in h)
            len_col = next(i for i, h in enumerate(headers) if "length" in h)

            for row in table[1:]:
                if max(sec_col, from_col, to_col, len_col) >= len(row):
                    continue
                length_val = _parse_number(row[len_col])
                from_val = _parse_chainage_km(row[from_col])
                to_val = _parse_chainage_km(row[to_col])
                if length_val is None:
                    continue
                row_snippet = " | ".join(row)
                sections.append(
                    ChainageSection(
                        section_id=ExtractedValue(
                            value=row[sec_col].strip(),
                            unit="",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=row_snippet,
                            confidence=0.98,
                        ),
                        from_km=ExtractedValue(
                            value=from_val,
                            unit="km",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=row_snippet,
                            confidence=0.96 if from_val is not None else 0.0,
                        ),
                        to_km=ExtractedValue(
                            value=to_val,
                            unit="km",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=row_snippet,
                            confidence=0.96 if to_val is not None else 0.0,
                        ),
                        length_km=ExtractedValue(
                            value=length_val,
                            unit="km",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=row_snippet,
                            confidence=0.98,
                        ),
                    )
                )
    return sections


def _extract_boq(pages: list[Page]) -> tuple[list[BoqLine], ExtractedValue, ExtractedValue]:
    boq_lines: list[BoqLine] = []
    boq_total = _null_val()
    culvert_boq = _null_val()

    for page in pages:
        for table in page.tables:
            if len(table) < 2:
                continue
            headers = [h.lower() for h in table[0]]
            item_col = next((i for i, h in enumerate(headers) if "item" in h or "description" in h), None)
            qty_col = next((i for i, h in enumerate(headers) if "qty" in h or "quantity" in h), None)
            unit_col = next((i for i, h in enumerate(headers) if "unit" in h), None)
            rate_col = next((i for i, h in enumerate(headers) if "rate" in h), None)
            amt_col = next((i for i, h in enumerate(headers) if "amount" in h), None)

            if None in (item_col, qty_col, rate_col, amt_col):
                continue

            assert item_col is not None
            assert qty_col is not None
            assert rate_col is not None
            assert amt_col is not None

            for row in table[1:]:
                if max(item_col, qty_col, rate_col, amt_col) >= len(row):
                    continue
                item_name = row[item_col].strip()
                row_snippet = " | ".join(row)
                amt_num = _parse_number(row[amt_col])

                if "boq total" in item_name.lower() or item_name.lower() == "total":
                    if amt_num is not None:
                        boq_total = ExtractedValue(
                            value=amt_num,
                            unit="INR",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=row_snippet,
                            confidence=0.98,
                        )
                    continue

                qty_num = _parse_number(row[qty_col])
                rate_num = _parse_number(row[rate_col])
                unit_str = row[unit_col].strip() if unit_col is not None and unit_col < len(row) else ""

                if not item_name or qty_num is None or rate_num is None or amt_num is None:
                    continue

                line = BoqLine(
                    item=ExtractedValue(
                        value=item_name,
                        unit="",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.98,
                    ),
                    qty=ExtractedValue(
                        value=qty_num,
                        unit=unit_str,
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.98,
                    ),
                    unit=ExtractedValue(
                        value=unit_str,
                        unit="",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.98,
                    ),
                    rate=ExtractedValue(
                        value=rate_num,
                        unit="INR",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.98,
                    ),
                    amount=ExtractedValue(
                        value=amt_num,
                        unit="INR",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.98,
                    ),
                )
                boq_lines.append(line)

                if "culvert" in item_name.lower() and culvert_boq.value is None:
                    culvert_boq = ExtractedValue(
                        value=int(qty_num),
                        unit=unit_str or "nos",
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=row_snippet,
                        confidence=0.97,
                    )

    return boq_lines, boq_total, culvert_boq


def _extract_land_costs(pages: list[Page]) -> tuple[ExtractedValue, ExtractedValue]:
    summary_cost = _null_val()
    chapter7_cost = _null_val()

    text_pattern = re.compile(
        r"(?:Total\s+)?Land\s+Acquisition(?:\s*&\s*R&R)?\s+Cost\s*[:\-]?\s*(?:INR|Rs\.?)?\s*(\d+(?:\.\d+)?)\s*(Crore|Cr|Lakh)?",
        re.IGNORECASE,
    )

    for page in pages:
        chap_lower = page.chapter.lower()
        if "chapter 6" in chap_lower or "cost" in chap_lower:
            for table in page.tables:
                for row in table:
                    if row and "land acquisition" in row[0].lower() and len(row) >= 2:
                        num = _parse_number(row[1])
                        if num is not None:
                            summary_cost = ExtractedValue(
                                value=num,
                                unit="INR Crore",
                                page=page.page_no,
                                chapter=page.chapter,
                                source_text_snippet=" | ".join(row),
                                confidence=0.97,
                            )

        if "chapter 7" in chap_lower or "land acquisition" in chap_lower:
            for table in page.tables:
                if not table:
                    continue
                headers = [h.lower() for h in table[0]]
                cost_col = next((i for i, h in enumerate(headers) if "cost" in h), None)
                if cost_col is not None:
                    for row in table[1:]:
                        if row and "land acquisition" in row[0].lower() and cost_col < len(row):
                            num = _parse_number(row[cost_col])
                            if num is not None:
                                chapter7_cost = ExtractedValue(
                                    value=num,
                                    unit="INR Crore",
                                    page=page.page_no,
                                    chapter=page.chapter,
                                    source_text_snippet=" | ".join(row),
                                    confidence=0.97,
                                )
            if chapter7_cost.value is None:
                m = text_pattern.search(page.text)
                if m:
                    chapter7_cost = ExtractedValue(
                        value=float(m.group(1)),
                        unit=f"INR {m.group(2) or 'Crore'}".strip(),
                        page=page.page_no,
                        chapter=page.chapter,
                        source_text_snippet=_snippet(page.text, m.start(), m.end()),
                        confidence=0.94,
                    )

    return summary_cost, chapter7_cost


def _extract_geometric_params(pages: list[Page]) -> tuple[ExtractedValue, ExtractedValue]:
    design_speed = _null_val()
    lane_width = _null_val()

    for page in pages:
        for table in page.tables:
            for row in table:
                if len(row) < 2:
                    continue
                key = row[0].lower()
                if "design speed" in key and design_speed.value is None:
                    num = _parse_number(row[1])
                    if num is not None:
                        design_speed = ExtractedValue(
                            value=num,
                            unit="km/h",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=" | ".join(row),
                            confidence=0.96,
                        )
                if "carriageway width" in key and lane_width.value is None:
                    m = re.search(r"(\d+(?:\.\d+)?)\s*m\s*\)", row[1])
                    num = float(m.group(1)) if m else _parse_number(row[1])
                    if num is not None:
                        lane_width = ExtractedValue(
                            value=num,
                            unit="m",
                            page=page.page_no,
                            chapter=page.chapter,
                            source_text_snippet=" | ".join(row),
                            confidence=0.94,
                        )
    return design_speed, lane_width


def extract_project_record(ingest_result: IngestResult) -> ProjectRecord:
    """Extract structured ProjectRecord with page-level evidence from ingested pages."""
    pages = ingest_result.pages
    boq_lines, boq_total, culvert_boq = _extract_boq(pages)
    land_summary, land_ch7 = _extract_land_costs(pages)
    design_speed, lane_width = _extract_geometric_params(pages)

    return ProjectRecord(
        project_length_km=_extract_project_length(pages),
        design_traffic_msa=_extract_design_traffic_all(pages),
        subgrade_cbr=_extract_subgrade_cbr(pages),
        culvert_count_report=_extract_culvert_count_report(pages),
        culvert_count_boq=culvert_boq,
        chainage_sections=_extract_chainage_sections(pages),
        boq_lines=boq_lines,
        boq_total=boq_total,
        land_cost_in_summary=land_summary,
        land_cost_in_chapter7=land_ch7,
        design_speed_kmph=design_speed,
        lane_width_m=lane_width,
        chapters_present=list(ingest_result.chapter_map.keys()),
    )
