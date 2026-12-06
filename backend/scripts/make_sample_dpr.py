"""Generate synthetic ~25-page sample DPR PDFs (clean and with planted errors).

All project identifiers, chainages, traffic counts, quantities, and costs are
completely fictional and created solely for testing and demonstration of DPRGuard.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BACKEND_DIR / "sample"


@dataclass
class PlantedErrorRecord:
    id: str
    description: str
    pages: list[int]


class PageTrackerDocTemplate(SimpleDocTemplate):
    """DocTemplate that records exact 1-based page numbers for tagged markers."""

    def __init__(self, filename: str, **kwargs: Any) -> None:
        super().__init__(filename, **kwargs)
        self.marker_pages: dict[str, list[int]] = {}

    def afterFlowable(self, flowable: Any) -> None:
        markers = getattr(flowable, "_dpr_markers", [])
        for marker in markers:
            self.marker_pages.setdefault(marker, []).append(self.page)


def _tag(flowable: Any, *markers: str) -> Any:
    existing = getattr(flowable, "_dpr_markers", [])
    flowable._dpr_markers = [*existing, *markers]
    return flowable


def _table_style() -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
    )


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DPRTitle",
            parent=base["Title"],
            fontSize=20,
            leading=25,
            textColor=colors.HexColor("#0f172a"),
            spaceAfter=10,
        ),
        "subtitle": ParagraphStyle(
            "DPRSubtitle",
            parent=base["Normal"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#334155"),
            spaceAfter=8,
        ),
        "chapter": ParagraphStyle(
            "DPRChapter",
            parent=base["Heading1"],
            fontSize=15,
            leading=20,
            textColor=colors.HexColor("#1e3a5f"),
            spaceBefore=4,
            spaceAfter=10,
        ),
        "section": ParagraphStyle(
            "DPRSection",
            parent=base["Heading2"],
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor("#1e293b"),
            spaceBefore=10,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "DPRBody",
            parent=base["Normal"],
            fontSize=9.5,
            leading=14,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=7,
        ),
        "note": ParagraphStyle(
            "DPRNote",
            parent=base["Normal"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#475569"),
            spaceAfter=6,
        ),
    }


def _filler_paragraphs(
    styles: dict[str, ParagraphStyle],
    topic: str,
    count: int = 3,
) -> list[Any]:
    items: list[Any] = []
    for idx in range(1, count + 1):
        items.append(
            Paragraph(
                f"{topic} — Technical Field Note {idx}: Synthetic engineering narrative "
                "documenting corridor reconnaissance, utility shifting coordination, "
                "drainage outfall alignment, and stage-wise quality assurance protocols "
                "for the fictional NH-XX four-laning corridor (km 0+000 to km 42+500). "
                "All survey measurements and material test parameters in this document are "
                "fictional and generated for automated validation testing.",
                styles["body"],
            )
        )
    return items


def build_dpr_pdf(output_path: Path, with_errors: bool) -> dict[str, list[int]]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = PageTrackerDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Synthetic DPR - NH-XX Four-laning",
    )
    styles = _styles()
    story: list[Any] = []

    # Page 1: Cover Page
    story.append(Spacer(1, 28 * mm))
    story.append(Paragraph("DETAILED PROJECT REPORT (SYNTHETIC SAMPLE)", styles["subtitle"]))
    story.append(
        Paragraph(
            "NH-XX Four-laning, km 0+000 to km 42+500",
            styles["title"],
        )
    )
    story.append(
        Paragraph(
            "Fictional Demonstration Package for Automated DPR Appraisal (DPRGuard)",
            styles["subtitle"],
        )
    )
    story.append(Spacer(1, 12 * mm))
    cover_tbl = Table(
        [
            ["Attribute", "Details"],
            ["Project Name", "NH-XX Four-laning, km 0+000 to km 42+500"],
            ["Corridor Status", "Synthetic / Fictional Test DPR"],
            ["Design Standards Referenced", "IRC:SP:84, IRC:37, IRC:73, MoRTH Specifications"],
            ["Variant", "Planted Discrepancies Edition" if with_errors else "Clean Reference Edition"],
        ],
        colWidths=[55 * mm, 115 * mm],
    )
    cover_tbl.setStyle(_table_style())
    story.append(cover_tbl)
    story.append(PageBreak())

    # Pages 2-4: Chapter 1 Project Summary
    story.append(Paragraph("Chapter 1: Project Summary", styles["chapter"]))
    story.append(
        _tag(
            Paragraph(
                "1.1 Project Overview: The proposed corridor covers NH-XX Four-laning, "
                "km 0+000 to km 42+500. Total Project Length: 42.5 km (42.500 km). "
                "The project upgrades an existing 2-lane carriageway to a 4-lane divided "
                "highway with paved shoulders.",
                styles["body"],
            ),
            "E2_CH1",
        )
    )
    summary_tbl = Table(
        [
            ["Parameter", "Value", "Remarks"],
            ["Project Corridor", "NH-XX Four-laning", "km 0+000 to km 42+500"],
            ["Project Length", "42.5 km", "Main carriageway"],
            ["Proposed Configuration", "4-Lane Divided", "IRC:SP:84 compliant"],
            ["Design Speed", "100 km/h", "Plain / rolling terrain"],
            ["Right of Way (ROW)", "60.0 m", "Proposed standard width"],
        ],
        colWidths=[52 * mm, 45 * mm, 73 * mm],
    )
    summary_tbl.setStyle(_table_style())
    story.append(summary_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 1 Executive Context", 4))
    story.append(PageBreak())

    story.append(Paragraph("1.2 Salient Features and Implementation Scope", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 1 Corridor Characteristics", 6))
    story.append(PageBreak())

    story.append(Paragraph("1.3 Baseline Risk & Stakeholder Summary", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 1 Institutional Framework", 5))
    story.append(PageBreak())

    # Pages 5-7: Chapter 2 Traffic Survey
    story.append(Paragraph("Chapter 2: Traffic Survey", styles["chapter"]))
    story.append(
        _tag(
            Paragraph(
                "2.1 Traffic Growth & Design Loading: Based on 7-day classified volume counts "
                "and axle load spectrum surveys along the corridor, the cumulative equivalent "
                "single axle load for the 15-year design life is adopted as Design Traffic: 48 msa.",
                styles["body"],
            ),
            "E1_CH2",
        )
    )
    traffic_tbl = Table(
        [
            ["Survey Station", "AADT (Vehicles/day)", "Commercial Vehicles/day", "Design Traffic (msa)"],
            ["Station T-1 (km 8+200)", "18,450", "4,120", "48 msa"],
            ["Station T-2 (km 24+600)", "19,120", "4,310", "48 msa"],
            ["Station T-3 (km 38+400)", "17,890", "3,980", "48 msa"],
        ],
        colWidths=[50 * mm, 40 * mm, 45 * mm, 35 * mm],
    )
    traffic_tbl.setStyle(_table_style())
    story.append(traffic_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 2 Axle Load Survey", 4))
    story.append(PageBreak())

    story.append(Paragraph("2.2 Seasonal Correction & Toll Plaza Projections", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 2 Growth Elasticity", 6))
    story.append(PageBreak())

    story.append(Paragraph("2.3 Traffic Demand Summary", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 2 Capacity Analysis", 5))
    story.append(PageBreak())

    # Pages 8-10: Chapter 3 Geometric Design
    story.append(Paragraph("Chapter 3: Geometric Design", styles["chapter"]))
    story.append(
        Paragraph(
            "3.1 Alignment Chainage Schedule: Geometric horizontal and vertical alignment "
            "has been engineered for 100 km/h ruling speed in plain terrain.",
            styles["body"],
        )
    )
    if with_errors:
        chainage_rows = [
            ["Section ID", "From Chainage", "To Chainage", "Section Length (km)", "Terrain"],
            ["SEC-01", "km 0+000", "km 12+500", "12.50", "Plain"],
            ["SEC-02", "km 12+500", "km 26+500", "14.00", "Plain"],
            ["SEC-03", "km 26+500", "km 41+800", "15.30", "Rolling"],
        ]
    else:
        chainage_rows = [
            ["Section ID", "From Chainage", "To Chainage", "Section Length (km)", "Terrain"],
            ["SEC-01", "km 0+000", "km 12+500", "12.50", "Plain"],
            ["SEC-02", "km 12+500", "km 27+000", "14.50", "Plain"],
            ["SEC-03", "km 27+000", "km 42+500", "15.50", "Rolling"],
        ]
    chainage_tbl = _tag(Table(chainage_rows, colWidths=[28 * mm, 35 * mm, 35 * mm, 42 * mm, 30 * mm]), "E2_CH3")
    chainage_tbl.setStyle(_table_style())
    story.append(chainage_tbl)
    story.append(Spacer(1, 5 * mm))
    geom_tbl = Table(
        [
            ["Geometric Parameter", "Adopted Value", "Reference Code"],
            ["Ruling Design Speed", "100 km/h", "IRC:SP:84 Cl. 2.2"],
            ["Carriageway Width (each side)", "7.0 m (2 x 3.5 m)", "IRC:SP:84 Cl. 2.5"],
            ["Median Width (raised)", "4.5 m", "IRC:SP:84 Cl. 2.7"],
            ["Paved Shoulder", "1.5 m", "IRC:SP:84 Cl. 2.6"],
            ["Minimum Stopping Sight Distance", "180 m", "IRC:73 Table 5.2"],
        ],
        colWidths=[65 * mm, 50 * mm, 55 * mm],
    )
    geom_tbl.setStyle(_table_style())
    story.append(geom_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 3 Horizontal Curve Schedule", 3))
    story.append(PageBreak())

    story.append(Paragraph("3.2 Vertical Profile & Sight Distance Verification", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 3 Gradient Profile", 6))
    story.append(PageBreak())

    story.append(Paragraph("3.3 Cross-Section Elements & Junction Layouts", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 3 Intersection Design", 5))
    story.append(PageBreak())

    # Pages 11-13: Chapter 4 Pavement Design
    story.append(Paragraph("Chapter 4: Pavement Design", styles["chapter"]))
    ch4_traffic = "62 msa" if with_errors else "48 msa"
    story.append(
        _tag(
            Paragraph(
                f"4.1 Flexible Pavement Composition (IRC:37): Flexible pavement thickness "
                f"for main carriageway is designed for Subgrade CBR: 8.0 % and "
                f"Design Traffic: {ch4_traffic} over a 15-year design horizon.",
                styles["body"],
            ),
            "E1_CH4",
        )
    )
    pave_tbl = Table(
        [
            ["Pavement Parameter", "Adopted Design Value", "Reference"],
            ["Design Subgrade CBR", "8.0 %", "IRC:37-2018"],
            ["Design Traffic", ch4_traffic, "Pavement Catalogue"],
            ["BC Thickness", "40 mm", "VG-40 Bitumen"],
            ["DBM Thickness", "110 mm" if with_errors else "95 mm", "MoRTH Sec. 505"],
            ["WMM Thickness", "250 mm", "MoRTH Sec. 406"],
            ["GSB Thickness", "200 mm", "MoRTH Sec. 401"],
        ],
        colWidths=[60 * mm, 55 * mm, 55 * mm],
    )
    pave_tbl.setStyle(_table_style())
    story.append(pave_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 4 Subgrade Soil Investigation", 4))
    story.append(PageBreak())

    story.append(Paragraph("4.2 Bituminous Mix Design & Overlay Computations", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 4 Resilient Modulus Check", 6))
    story.append(PageBreak())

    story.append(Paragraph("4.3 Service Road & Toll Plaza Rigid Pavement", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 4 Rigid Pavement Notes", 5))
    story.append(PageBreak())

    # Pages 14-16: Chapter 5 Structures
    story.append(Paragraph("Chapter 5: Structures", styles["chapter"]))
    story.append(
        _tag(
            Paragraph(
                "5.1 Cross-Drainage and Bridge Inventory: Hydraulic and structural "
                "inventory identifies 2 Major Bridges, 7 Minor Bridges, 1 ROB, and "
                "Total Culverts: 38 nos. along the 4-lane alignment.",
                styles["body"],
            ),
            "E3_CH5",
        )
    )
    struct_tbl = Table(
        [
            ["Structure Type", "Count (Nos.)", "Design Standard", "Remarks"],
            ["Major Bridges", "2", "IRC:6 / IRC:112", "River crossings"],
            ["Minor Bridges", "7", "IRC:6 / IRC:112", "Stream crossings"],
            ["Rail Over Bridge (ROB)", "1", "RDSO / IRC", "km 31+450"],
            ["Box & Pipe Culverts", "38", "IRC:SP:13", "Total Culverts: 38"],
        ],
        colWidths=[52 * mm, 32 * mm, 42 * mm, 44 * mm],
    )
    struct_tbl.setStyle(_table_style())
    story.append(struct_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 5 Hydrological Design", 4))
    story.append(PageBreak())

    story.append(Paragraph("5.2 General Arrangement Drawing (GAD) Summary", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 5 Foundation & Substructure", 6))
    story.append(PageBreak())

    story.append(Paragraph("5.3 Culvert Hydraulic Schedule", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 5 Scour & Protection Works", 5))
    story.append(PageBreak())

    # Pages 17-21: Chapter 6 BOQ & Cost
    story.append(Paragraph("Chapter 6: BOQ & Cost", styles["chapter"]))
    story.append(
        Paragraph(
            "6.1 Bill of Quantities (BOQ): Abstract of quantities and unit rates "
            "compiled from SOR 2025-26 for civil construction items (all amounts in INR).",
            styles["body"],
        )
    )

    culvert_qty = 36 if with_errors else 38
    culvert_amt = culvert_qty * 1250000

    # E4: GSB quantity * rate = 85000 * 1850 = 157250000; in errors PDF plant 165000000
    gsb_qty = 85000
    gsb_rate = 1850
    gsb_amt = 165000000 if with_errors else (gsb_qty * gsb_rate)

    boq_items = [
        ("Clearing and Grubbing", 170, "ha", 45000, 170 * 45000),
        ("Earthwork in Embankment", 950000, "cum", 320, 950000 * 320),
        ("Granular Sub-Base (GSB)", gsb_qty, "cum", gsb_rate, gsb_amt),
        ("Wet Mix Macadam (WMM)", 92000, "cum", 2250, 92000 * 2250),
        ("Dense Bituminous Macadam (DBM)", 46000, "cum", 9800, 46000 * 9800),
        ("Box and Pipe Culverts", culvert_qty, "nos", 1250000, culvert_amt),
    ]
    computed_sum = sum(row[4] for row in boq_items)
    # E5: BOQ total mismatch in errors PDF
    displayed_total = (computed_sum + 42500000) if with_errors else computed_sum

    boq_rows = [["Item Description", "Quantity", "Unit", "Rate (INR)", "Amount (INR)"]]
    for item, qty, unit, rate, amt in boq_items:
        boq_rows.append([item, f"{qty:,}", unit, f"{rate:,}", f"{amt:,}"])
    boq_rows.append(["BOQ Total", "", "", "", f"{displayed_total:,}"])

    boq_tbl = Table(boq_rows, colWidths=[64 * mm, 24 * mm, 18 * mm, 28 * mm, 36 * mm])
    boq_tbl.setStyle(_table_style())
    if with_errors:
        _tag(boq_tbl, "E3_CH6")
        _tag(boq_tbl, "E4_CH6")
        _tag(boq_tbl, "E5_CH6")
    story.append(boq_tbl)
    story.append(Spacer(1, 4 * mm))
    if with_errors:
        story.append(_tag(Paragraph("BOQ Verification Note: Amounts compiled in INR.", styles["note"]), "E4_E5_NOTE"))
    story.extend(_filler_paragraphs(styles, "Chapter 6 Rate Analysis Basis", 3))
    story.append(PageBreak())

    story.append(Paragraph("6.2 Abstract of Project Cost Summary", styles["section"]))
    cost_sum_tbl = _tag(
        Table(
            [
                ["Cost Component", "Amount (INR Crore)", "Reference Chapter"],
                ["Civil Works (Road & Structures)", f"{displayed_total / 1e7:.2f}", "Chapter 6"],
                ["Land Acquisition & R&R Cost", "185.00", "Chapter 7"],
                ["Utility Shifting & Environmental EMP", "24.50", "Chapter 1"],
                ["Contingencies & Supervision", "32.00", "Chapter 6"],
            ],
            colWidths=[75 * mm, 45 * mm, 50 * mm],
        ),
        "E6_CH6",
    )
    cost_sum_tbl.setStyle(_table_style())
    story.append(cost_sum_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 6 Financial Summary", 5))
    story.append(PageBreak())

    story.append(Paragraph("6.3 Earthwork & Pavement Quantity Backup", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 6 Lead Chart & Quarry Analysis", 6))
    story.append(PageBreak())

    story.append(Paragraph("6.4 Structure Quantity Schedule Backup", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 6 Reinforcement & Concrete Abstract", 6))
    story.append(PageBreak())

    story.append(Paragraph("6.5 Escalation & Maintenance Provisions", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 6 Operation & Maintenance", 5))
    story.append(PageBreak())

    # Pages 22-25: Chapter 7 Land Acquisition
    story.append(Paragraph("Chapter 7: Land Acquisition", styles["chapter"]))
    if with_errors:
        story.append(
            _tag(
                Paragraph(
                    "7.1 Land Acquisition Plan: Total proposed land acquisition covers "
                    "148.5 hectares across 14 revenue villages. Detailed land valuation "
                    "schedule and compensation abstract are omitted pending district "
                    "collector notification.",
                    styles["body"],
                ),
                "E6_CH7",
            )
        )
        la_tbl = Table(
            [
                ["Village Cluster", "Existing ROW (m)", "Proposed ROW (m)", "Area to Acquire (ha)"],
                ["Cluster A (km 0 to km 15)", "30", "60", "51.2"],
                ["Cluster B (km 15 to km 30)", "30", "60", "53.8"],
                ["Cluster C (km 30 to km 42.5)", "30", "60", "43.5"],
            ],
            colWidths=[60 * mm, 35 * mm, 35 * mm, 40 * mm],
        )
        la_tbl.setStyle(_table_style())
        story.append(la_tbl)
    else:
        story.append(
            Paragraph(
                "7.1 Land Acquisition Plan & Compensation Abstract: Total proposed land "
                "acquisition covers 148.5 hectares across 14 revenue villages. "
                "Land Acquisition & R&R Cost: INR 185.00 Crore, matching Chapter 6 Cost Summary.",
                styles["body"],
            )
        )
        la_tbl = Table(
            [
                ["Village Cluster", "Area to Acquire (ha)", "Rate / Compensation Basis", "Cost (INR Crore)"],
                ["Cluster A (km 0 to km 15)", "51.2", "RFCTLARR Act 2013", "64.00"],
                ["Cluster B (km 15 to km 30)", "53.8", "RFCTLARR Act 2013", "67.50"],
                ["Cluster C (km 30 to km 42.5)", "43.5", "RFCTLARR Act 2013", "53.50"],
                ["Total Land Acquisition & R&R Cost", "148.5", "Verified", "185.00"],
            ],
            colWidths=[55 * mm, 35 * mm, 45 * mm, 35 * mm],
        )
        la_tbl.setStyle(_table_style())
        story.append(la_tbl)
    story.extend(_filler_paragraphs(styles, "Chapter 7 Social Impact & R&R", 4))
    story.append(PageBreak())

    story.append(Paragraph("7.2 Forest Clearance & Wildlife Corridor Status", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 7 Statutory Clearances", 6))
    story.append(PageBreak())

    story.append(Paragraph("7.3 Utility Shifting & Joint Inspection Records", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 7 Utility Relocation", 6))
    story.append(PageBreak())

    story.append(Paragraph("7.4 Conclusion & Appraisal Readiness Checklist", styles["section"]))
    story.extend(_filler_paragraphs(styles, "Chapter 7 Submission Sign-off", 5))

    doc.build(story)
    return doc.marker_pages


def generate_samples(sample_dir: Path = SAMPLE_DIR) -> list[PlantedErrorRecord]:
    clean_pdf = sample_dir / "dpr_clean.pdf"
    errors_pdf = sample_dir / "dpr_with_errors.pdf"
    errors_json = sample_dir / "planted_errors.json"

    build_dpr_pdf(clean_pdf, with_errors=False)
    marker_pages = build_dpr_pdf(errors_pdf, with_errors=True)

    planted = [
        PlantedErrorRecord(
            id="E1",
            description="Design traffic is 48 msa in Chapter 2 but 62 msa in Chapter 4",
            pages=sorted(set(marker_pages.get("E1_CH2", []) + marker_pages.get("E1_CH4", []))),
        ),
        PlantedErrorRecord(
            id="E2",
            description="Project length is 42.5 km in Chapter 1 but chainages in Chapter 3 sum to 41.8 km",
            pages=sorted(set(marker_pages.get("E2_CH1", []) + marker_pages.get("E2_CH3", []))),
        ),
        PlantedErrorRecord(
            id="E3",
            description="Culvert count is 38 in Chapter 5 but 36 in the BOQ",
            pages=sorted(set(marker_pages.get("E3_CH5", []) + marker_pages.get("E3_CH6", []))),
        ),
        PlantedErrorRecord(
            id="E4",
            description="BOQ line 'Granular Sub-Base (GSB)' has quantity x rate != amount (85,000 x 1,850 = 157,250,000 vs 165,000,000)",
            pages=sorted(set(marker_pages.get("E4_CH6", []) or marker_pages.get("E4_E5_NOTE", []))),
        ),
        PlantedErrorRecord(
            id="E5",
            description="BOQ total != sum of line amounts",
            pages=sorted(set(marker_pages.get("E5_CH6", []) or marker_pages.get("E4_E5_NOTE", []))),
        ),
        PlantedErrorRecord(
            id="E6",
            description="Chapter 7 is missing the land acquisition cost line that the Chapter 6 cost summary includes",
            pages=sorted(set(marker_pages.get("E6_CH6", []) + marker_pages.get("E6_CH7", []))),
        ),
    ]

    errors_json.write_text(
        json.dumps(
            [{"id": e.id, "description": e.description, "pages": e.pages} for e in planted],
            indent=2,
        ),
        encoding="utf-8",
    )
    return planted


def main() -> None:
    planted = generate_samples()
    print(f"Generated clean PDF: {SAMPLE_DIR / 'dpr_clean.pdf'}")
    print(f"Generated errors PDF: {SAMPLE_DIR / 'dpr_with_errors.pdf'}")
    print(f"Generated planted errors manifest: {SAMPLE_DIR / 'planted_errors.json'}")
    for err in planted:
        print(f"{err.id}: pages={err.pages} | {err.description}")


if __name__ == "__main__":
    main()
