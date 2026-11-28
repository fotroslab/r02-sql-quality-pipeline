"""Generate the one-page client-preview PDF for the R02 pipeline.

Output: handoff/r02_pipeline_overview.pdf
Regenerate with: python scripts/make_overview_pdf.py
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "handoff" / "r02_pipeline_overview.pdf"

ACCENT = colors.HexColor("#1F4E79")
LIGHT = colors.HexColor("#EEF3F8")
GREY = colors.HexColor("#555555")

TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=ACCENT)
SUB = ParagraphStyle("sub", fontName="Helvetica", fontSize=9.5, leading=13, textColor=GREY)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=ACCENT, spaceBefore=6)
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, textColor=colors.HexColor("#222222"))
SMALL = ParagraphStyle("small", fontName="Helvetica", fontSize=7.8, leading=10.5, textColor=GREY)
CELL = ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11, textColor=colors.HexColor("#222222"))
CELLB = ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.6, leading=11, textColor=colors.white)


def main() -> None:
    story = []
    story.append(Paragraph("R02 — Spreadsheet-to-SQL Batch Quality Pipeline", TITLE))
    story.append(Spacer(1, 2))
    story.append(Paragraph(
        "Portfolio project · self-initiated concept and planned demo, not a client engagement · "
        "builder: fotroslab (github.com/fotroslab) · 27 Nov 2026", SUB))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.2, color=ACCENT))

    story.append(Paragraph("What it is", H2))
    story.append(Paragraph(
        "A local, repeatable pipeline that ingests spreadsheet batches (.xlsx/.csv) into a "
        "quality-controlled SQLite analytical table — with an idempotent replay guarantee, a "
        "row-and-amount reconciliation contract, a full exception and lineage ledger, and a "
        "read-only Excel handoff workbook. Demonstrated end-to-end on real transactional data "
        "(UCI Online Retail, CC BY 4.0).", BODY))

    story.append(Paragraph("Pipeline", H2))
    flow = Table(
        [[Paragraph("<b>Intake</b><br/>SHA-256 + schema check", CELL),
          Paragraph("<b>Validate</b><br/>reason codes, flags", CELL),
          Paragraph("<b>Stage</b><br/>dispositions in memory", CELL),
          Paragraph("<b>Commit</b><br/>one transaction, rollback-safe", CELL),
          Paragraph("<b>Reconcile</b><br/>Excel handoff + controls", CELL)]],
        colWidths=[34 * mm] * 5,
    )
    flow.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.8, ACCENT),
        ("INNERGRID", (0, 0), (-1, -1), 0.8, ACCENT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(flow)

    story.append(Paragraph("Verified run on real data (2,000-row subset + two replay batches)", H2))
    data = [
        [Paragraph("<b>Batch</b>", CELLB), Paragraph("<b>File</b>", CELLB),
         Paragraph("<b>Rows</b>", CELLB), Paragraph("<b>Accepted new</b>", CELLB),
         Paragraph("<b>Duplicates</b>", CELLB), Paragraph("<b>Conflicts</b>", CELLB),
         Paragraph("<b>Counts match</b>", CELLB)],
        [Paragraph("B-001", CELL), Paragraph("first 2,000 source rows", CELL), Paragraph("2,000", CELL),
         Paragraph("1,917", CELL), Paragraph("34", CELL), Paragraph("49", CELL), Paragraph("yes", CELL)],
        [Paragraph("B-002", CELL), Paragraph("replay slice of loaded range", CELL), Paragraph("1,600", CELL),
         Paragraph("<b>0</b>", CELL), Paragraph("1,552", CELL), Paragraph("48", CELL), Paragraph("yes", CELL)],
        [Paragraph("B-003", CELL), Paragraph("same rows, columns reversed", CELL), Paragraph("2,000", CELL),
         Paragraph("<b>0</b>", CELL), Paragraph("1,951", CELL), Paragraph("49", CELL), Paragraph("yes", CELL)],
    ]
    tbl = Table(data, colWidths=[16 * mm, 55 * mm, 14 * mm, 22 * mm, 22 * mm, 20 * mm, 21 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B9C9D9")),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "Amount control: source £37,814.17 = accepted £37,381.61 + duplicates £144.75 + conflicts £287.81 "
        "(reconciles = 1 on every batch). Replay batches added zero rows and zero amount — idempotency proven "
        "at scale. Conflict queue: 42 distinct keys, exactly matching the 42 conflict groups found independently "
        "in source profiling. Every source row carries exactly one lineage disposition.", SMALL))

    story.append(Paragraph("Quality contract enforced by the store", H2))
    contract = [
        "Idempotent replay — the file hash is lineage metadata, never the dedup key; the logical key is "
        "invoice + item + timestamp + customer.",
        "Counting contract — every source row gets exactly one disposition (accepted / corrected / duplicate / "
        "rejected / conflicted); enforced per batch and checked by control queries.",
        "Exceptions, not silences — invalid date, unknown currency, unparseable amount and other failures are "
        "rejected with reason codes; null is never coerced to zero.",
        "Conflict queue — same key with an incompatible payload and no allowed revision goes to human review; "
        "the stored record is never silently overwritten.",
        "Transactional commit — a crash mid-batch rolls back completely; the batch ledger records the attempt "
        "and a retry re-runs cleanly.",
        "Lineage — batches, file fingerprints, per-row dispositions, quality flags and control totals are "
        "queryable in SQLite and exported to a read-only Excel workbook.",
    ]
    for c in contract:
        story.append(Paragraph("•  " + c, BODY))

    story.append(Paragraph("Deliverables & tests", H2))
    story.append(Paragraph(
        "SQLite store + schema and control queries · Python ingestion and validation modules · pytest suite "
        "(13/13 passing: replay idempotency, rollback + retry, conflict queue, correction audit, unknown currency, "
        "schema drift, counting contract) · reconciliation workbooks (real + labeled synthetic fixtures) · "
        "DATA_CARD, LIMITATIONS, RUNBOOK and HANDOFF documentation. Power BI is an optional future extension on "
        "the defined output contract; no .pbix is included.", BODY))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT))
    story.append(Paragraph(
        "Disclosure: self-initiated portfolio concept and planned, self-run demonstration — not a client "
        "engagement. All figures are outputs of runs executed on 2026-11-27 and reproducible from this "
        "repository. Real data: UCI Online Retail (Chen, Sain et al.), CC BY 4.0, DOI 10.24432/C5BW33; "
        "attribution required and provided. Builder: fotroslab — github.com/fotroslab.", SMALL))

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=14 * mm, bottomMargin=12 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            title="R02 — Spreadsheet-to-SQL Batch Quality Pipeline",
                            author="fotroslab")
    doc.build(story)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
