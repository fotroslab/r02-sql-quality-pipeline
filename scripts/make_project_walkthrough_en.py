"""Generate the full project walkthrough PDF (English).

Output: PROJECT_WALKTHROUGH.pdf at the repository root.
Regenerate with: python scripts/make_project_walkthrough_en.py

The complete project story for a reviewer with no tools installed:
problem, approach, tools, data, architecture, results, verification,
before/after evidence, and deliverables. Same visual identity as the
one-page overview and the site.
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import (
    HRFlowable, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "PROJECT_WALKTHROUGH.pdf"
CHART = ROOT / "handoff" / "before_after_quality.png"

ACCENT = colors.HexColor("#1F4E79")
LIGHT = colors.HexColor("#EEF3F8")
GREY = colors.HexColor("#555555")
BOXBG = colors.HexColor("#F7F9FB")
CODEBG = colors.HexColor("#F4F4F4")
CONTENT_W = A4[0] - 30 * mm

TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=25, textColor=ACCENT)
SUB = ParagraphStyle("sub", fontName="Helvetica", fontSize=9, leading=13, textColor=GREY)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12.5, leading=15, textColor=ACCENT, spaceBefore=4)
H3 = ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=ACCENT, spaceBefore=6)
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13.8, textColor=colors.HexColor("#222222"))
SMALL = ParagraphStyle("small", fontName="Helvetica", fontSize=7.8, leading=11, textColor=GREY)
CELL = ParagraphStyle("cell", fontName="Helvetica", fontSize=8.4, leading=11.5, textColor=colors.HexColor("#222222"))
CELLB = ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.4, leading=11.5, textColor=colors.white)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=8.2, leading=12, textColor=colors.HexColor("#222222"))
TOC = ParagraphStyle("toc", fontName="Helvetica", fontSize=10, leading=19, textColor=colors.HexColor("#222222"))


def section(story, title):
    story.append(Paragraph(title, H2))
    story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#B9C9D9")))
    story.append(Spacer(1, 4))


def table(headers, rows, widths_mm):
    data = [[Paragraph(f"<b>{h}</b>", CELLB) for h in headers]]
    for row in rows:
        data.append([Paragraph(str(c), CELL) for c in row])
    t = Table(data, colWidths=[w * mm for w in widths_mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B9C9D9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def card(story, text):
    box = Table([[Paragraph(text, BODY)]], colWidths=[CONTENT_W])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BOXBG),
        ("BOX", (0, 0), (-1, -1), 0.8, ACCENT),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(box)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(GREY)
    canvas.drawCentredString(
        A4[0] / 2, 8 * mm,
        f"R02 — Spreadsheet-to-SQL Batch Quality Pipeline · project walkthrough · fotroslab (github.com/fotroslab) · page {doc.page}",
    )
    canvas.restoreState()


def main() -> None:
    story = []

    # ================= Page 1 — cover =================
    story.append(Spacer(1, 30))
    story.append(Paragraph("R02 — Spreadsheet-to-SQL<br/>Batch Quality Pipeline", TITLE))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Project walkthrough: from the problem to the verified result", SUB))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.2, color=ACCENT))
    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "A local, repeatable ingestion pipeline that turns spreadsheet batches into a quality-controlled SQLite "
        "analytical table — with an exception ledger, per-row lineage, control totals, and a read-only Excel "
        "reconciliation handoff.", BODY))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Self-initiated portfolio concept and planned demo — not a client engagement.<br/>"
        "Builder: <b>fotroslab</b> — github.com/fotroslab · 2026-11-27", SMALL))
    story.append(Spacer(1, 24))

    story.append(Paragraph("Contents", H2))
    story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#B9C9D9")))
    story.append(Spacer(1, 6))
    toc = [
        "1 · The problem — what breaks when spreadsheets become a database",
        "2 · The approach — a five-stage production line for data",
        "3 · Tools used — a deliberately boring, transparent stack",
        "4 · The data — real transactions, labeled test fixtures",
        "5 · The architecture — what is stored and how",
        "6 · What it solves — eight data-quality guarantees",
        "7 · Results — verified run on real data",
        "8 · Before / after — the same batch, two pictures",
        "9 · Verification & honest limits — tested vs not tested",
        "10 · Deliverables & how to see everything live",
    ]
    for line in toc:
        story.append(Paragraph(line, TOC))
    story.append(Spacer(1, 20))
    stats = [
        ["1,917", "logical rows accepted"],
        ["£37,381.61", "accepted amount, reconciled"],
        ["0", "new rows on replay batches"],
        ["13 / 13", "automated tests passing"],
    ]
    data = [[Paragraph(f"<b>{v}</b><br/><font size=7.2 color='#DFE9F3'>{k}</font>", ParagraphStyle(
        "st", fontName="Helvetica", fontSize=15, leading=19, textColor=colors.white, alignment=TA_CENTER))
        for v, k in stats]]
    t = Table(data, colWidths=[CONTENT_W / 4] * 4)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ACCENT),
        ("INNERGRID", (0, 0), (-1, -1), 0.8, colors.HexColor("#3D6E9C")),
        ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(t)
    story.append(PageBreak())

    # ================= Page 2 — problem =================
    section(story, "1 · The problem")
    story.append(Paragraph(
        "Small businesses run on spreadsheets. Every week, new Excel files arrive: sales exports, invoice dumps, "
        "corrections sent by email. Someone copy-pastes them into a master workbook or imports them into a database — "
        "and that is exactly where things start to break:", BODY))
    for b in [
        "<b>Hidden duplicates.</b> The same row exported twice (or the file imported twice) silently doubles revenue "
        "in every report.",
        "<b>Broken values.</b> Dates like \u201cnot-a-date\u201d, negative prices, text in number columns — nobody notices "
        "until a monthly total looks wrong.",
        "<b>Silent corruption.</b> Empty cells become zeros, zeros become averages; data is \u201crepaired\u201d without a trace.",
        "<b>No accountability.</b> When a number looks wrong, nobody can answer: which file, which row, which decision "
        "produced it?",
        "<b>Fragile loads.</b> An import that crashes halfway leaves a half-loaded table behind — the worst state possible: "
        "nobody knows what is in and what is not.",
        "<b>Unverifiable totals.</b> Reports that cannot prove \u201cthe parts sum to the whole\u201d are opinions, not numbers.",
    ]:
        story.append(Paragraph("•  " + b, BODY))
    story.append(Spacer(1, 6))
    card(story,
         "<b>The core question of this project:</b> can a single batch of messy spreadsheet data be loaded into an "
         "analytical table in a way that is <b>idempotent</b> (never doubles), <b>honest</b> (nothing changes silently), "
         "<b>auditable</b> (every row has a traceable fate), and <b>reconciled</b> (row counts and money totals provably "
         "add up)?")

    section(story, "2 · The approach — a five-stage production line")
    stages = [
        ("1 · Intake", "The file is fingerprinted with SHA-256 and its schema (column names) is checked before anything loads."),
        ("2 · Validate", "Every row is parsed and inspected: date, quantity, price, currency. Each defect gets a machine-readable reason code; each accepted quirk gets a quality flag."),
        ("3 · Stage", "All decisions happen in memory first: every row receives exactly one disposition (accepted / corrected / duplicate / rejected / conflicted)."),
        ("4 · Commit", "One atomic SQLite transaction writes everything — or nothing. A crash rolls the batch back completely and the attempt is recorded."),
        ("5 · Reconcile", "Control queries and a read-only Excel workbook prove that row counts and amounts reconcile with the source file."),
    ]
    data = [[Paragraph(f"<b>{a}</b>", ParagraphStyle("s1", parent=CELL, textColor=ACCENT)), Paragraph(b, CELL)] for a, b in stages]
    t = Table(data, colWidths=[30 * mm, CONTENT_W - 30 * mm])
    t.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B9C9D9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "The identity rule behind everything: the <b>file hash is only a fingerprint</b> (lineage metadata) — never the "
        "deduplication key. The logical identity of a record is its <b>business key</b>: invoice number + stock code + "
        "invoice timestamp + customer. That is why re-reading the same data in a different file, or even with reordered "
        "columns, can never create a second copy.", BODY))
    story.append(PageBreak())

    # ================= Page 3 — tools & data =================
    section(story, "3 · Tools used")
    story.append(Paragraph(
        "The stack is deliberately small, standard and transparent — every piece is free, open-source and runs offline "
        "on a laptop:", BODY))
    story.append(table(
        ["Tool", "Role in the project"],
        [
            ["Python 3.13", "the whole pipeline in one readable language"],
            ["pandas", "spreadsheet reading (xlsx/csv) and per-row parsing"],
            ["SQLite", "the analytical store — one file, zero servers, zero admin"],
            ["openpyxl", "writing the read-only reconciliation workbook (Excel)"],
            ["pytest", "the acceptance test suite locking in every guarantee"],
            ["reportlab + matplotlib", "this walkthrough and the result charts"],
            ["GitHub + GitHub Pages", "public code and the live project site (no install needed to view results)"],
        ],
        [42, 142],
    ))
    story.append(Paragraph(
        "What was <i>not</i> used matters too: no cloud service, no licensed database, no black-box ETL tool. Everything "
        "in this project can be inspected line by line and re-run by anyone in about a minute.", SMALL))

    section(story, "4 · The data — real transactions, labeled test fixtures")
    story.append(table(
        ["Source", "What it is", "Why it is here"],
        [
            ["<b>UCI Online Retail</b> (real)<br/>CC BY 4.0 · DOI 10.24432/C5BW33",
             "541,909 actual online-retail transactions, Nov 2010 – Dec 2011, UK-based non-store retailer; "
             "InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country",
             "the primary demonstration dataset — real messiness: guest checkouts, cancellations, duplicates, "
             "same-key rows with different values"],
            ["<b>Labeled synthetic fixtures</b> (7 tiny files)",
             "hand-authored test rows with owner approval, carrying the SYNTHETIC_FIXTURE origin label",
             "exercising paths the real single-currency, revision-less data cannot cover: revision corrections, "
             "unknown currency, schema drift, empty batch"],
        ],
        [42, 78, 64],
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Real and synthetic are <b>never mixed</b>: separate databases (data/demo_real.db vs data/demo_synthetic.db), "
        "separate workbooks, and a data_origin label (REAL vs SYNTHETIC_FIXTURE) on every lineage row. The raw source "
        "file's SHA-256 is documented in DATA_CARD.md so the exact bytes can be verified.", BODY))
    story.append(Spacer(1, 6))
    story.append(Paragraph("What the real data actually looks like (profiled with pandas before any engineering):", H3))
    story.append(table(
        ["Finding in the raw 541,909-row source", "Count", "Pipeline treatment"],
        [
            ["Missing CustomerID (guest checkouts)", "135,080", "accepted with CUSTOMER_MISSING quality flag"],
            ["Exact full duplicate rows", "10,151", "deduplicated by logical key"],
            ["Multi-row logical-key groups (same key)", "9,688 groups", "payload compared: duplicate or conflict"],
            ["Same key, different Quantity/UnitPrice", "5,080 / 526 groups", "conflict queue with human-review status"],
            ["Negative Quantity (cancellation credits)", "10,624", "parsed as signed amounts (credits stay credits)"],
            ["Zero / negative UnitPrice", "2,515 / 2", "zero price accepted with flag; negative price rejected"],
            ["Null Description", "1,454", "accepted; description is not part of the logical key"],
        ],
        [78, 26, 80],
    ))
    story.append(PageBreak())

    # ================= Page 4 — architecture =================
    section(story, "5 · The architecture — what is stored and how")
    story.append(Paragraph(
        "One SQLite file holds the whole store. Tables are separated by purpose: the clean analytical table, the "
        "audit trail, the exception ledgers, and the control totals. Views on top make review queries one-liners.", BODY))
    story.append(table(
        ["Object", "Purpose"],
        [
            ["batches", "one row per ingestion attempt: file name, SHA-256, origin, status (COMMITTED / ROLLED_BACK / FAILED_SCHEMA / EMPTY / UNREADABLE_FILE), counters"],
            ["accepted_records", "the clean analytical table — one current version per logical key, unique-index enforced"],
            ["record_history", "full audit trail: NEW / SUPERSEDED / CORRECTION events with the old values"],
            ["rejected_records", "every rejected row with its reason codes and the original raw row (nothing disappears)"],
            ["conflicted_records", "same key + incompatible payload → incoming vs stored payloads side by side, status PENDING_REVIEW"],
            ["lineage", "exactly one disposition entry per source row per batch — the counting contract's backbone"],
            ["quality_flags", "per-batch counts of accepted-with-flag quirks (CUSTOMER_MISSING, ZERO_PRICE)"],
            ["control_totals", "per batch and currency: source total vs disposition partition + reconciles flag"],
            ["v_batch_summary / v_reconciliation / ...", "ready-made review views driving the Excel workbook and the control queries"],
        ],
        [52, 132],
    ))
    story.append(Spacer(1, 8))
    story.append(Paragraph("The disposition decision for every row, in one table:", H3))
    story.append(table(
        ["Condition", "Disposition"],
        [
            ["row valid, key not stored before", "ACCEPTED_NEW (with quality flags if quirks exist)"],
            ["row identical to the stored version (same payload)", "DUPLICATE_SKIPPED — counted, never re-inserted"],
            ["same key, higher revision, any payload", "CORRECTION — supersedes stored version; old values move to record_history"],
            ["same key, not higher revision, different payload", "CONFLICTED — queued for human review; store untouched"],
            ["invalid date / quantity / price / business key", "REJECTED — once, with ALL reason codes joined by ';'"],
            ["currency outside the allowlist (GBP)", "REJECTED (UNKNOWN_CURRENCY) — amount reported under UNKNOWN bucket"],
            ["file missing a required column", "FAILED_SCHEMA — nothing loads at all"],
        ],
        [84, 100],
    ))

    section(story, "6 · What it solves — the guarantees, in plain words")
    for b in [
        "<b>Reading the same data twice never doubles it</b> — idempotent replay by logical key, proven with reordered-column files.",
        "<b>Every row is accounted for</b> — accepted + corrected + duplicates + rejected + conflicted must equal the file's row count, checked automatically.",
        "<b>Every pound is accounted for</b> — the parseable source amount must equal the disposition partition per currency; a mismatch lights a red flag.",
        "<b>Nothing changes silently</b> — broken rows are rejected with reason codes; quirks are accepted with flags; null is never coerced to zero.",
        "<b>Conflicts go to humans, not luck</b> — the stored record is never overwritten without an allowed revision.",
        "<b>Failures are safe</b> — atomic transactions: a crash leaves no half-loaded batch, and the attempt is still recorded.",
        "<b>Everything is traceable</b> — which file, which hash, which row, which decision: lineage answers it in one query.",
        "<b>Review needs no tools</b> — a read-only Excel workbook plus control queries mean an auditor verifies everything without touching the database.",
    ]:
        story.append(Paragraph("•  " + b, BODY))
    story.append(PageBreak())

    # ================= Page 5 — results =================
    section(story, "7 · Results — verified run on real data")
    story.append(Paragraph(
        "Three batches were ingested into data/demo_real.db on 2026-11-27: the 2,000-row real subset, then two replay "
        "batches built from the same range. Every number below is the output of the actual run and is reproducible "
        "from the repository.", BODY))
    story.append(table(
        ["Batch", "File (real data)", "Rows", "Accepted new", "Duplicates", "Conflicts", "Rejected", "Controls"],
        [
            ["B-001", "first 2,000 source rows", "2,000", "1,917", "34", "49", "0", "counts_match = 1 ✓"],
            ["B-002", "replay slice of the loaded range", "1,600", "<b>0</b>", "1,552", "48", "0", "match ✓"],
            ["B-003", "same rows, columns reversed", "2,000", "<b>0</b>", "1,951", "49", "0", "match ✓"],
        ],
        [15, 45, 13, 21, 20, 19, 18, 33],
    ))
    story.append(Spacer(1, 6))
    card(story,
         "<b>The idempotency proof:</b> batches 002 and 003 replay data that batch 001 had already loaded — including "
         "a file whose columns were deliberately reversed. Result: <b>zero</b> new rows, <b>zero</b> new amount. Final "
         "accepted state stays exactly <b>1,917 logical rows worth £37,381.61</b>.")
    story.append(Spacer(1, 6))
    story.append(Paragraph("Amount reconciliation for batch B-001 (control_totals, currency GBP):", H3))
    story.append(table(
        ["Source parseable total", "= Accepted", "+ Duplicates", "+ Conflicts", "+ Rejected", "Flag"],
        [
            ["£37,814.17", "£37,381.61", "£144.75", "£287.81", "£0.00", "reconciles = 1 ✓"],
        ],
        [34, 28, 28, 28, 26, 22],
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Independently verified:</b> source profiling before the build found 42 logical-key conflict groups in the "
        "2,000-row subset — the pipeline's conflict queue ended with exactly 42 distinct keys. Lineage coverage equals "
        "source rows for every batch, and the accepted table reports zero duplicate logical keys.", BODY))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Synthetic fixture paths (separate store):</b> revision correction supersedes the stored version and writes "
        "a NEW/SUPERSEDED/CORRECTION audit trail; a same-revision different payload goes to the review queue; an "
        "unknown currency is rejected and reported in the UNKNOWN bucket; a multi-error row is rejected once with all "
        "three reason codes; a six-row mixed batch reconciles to the penny on both the row and amount contracts.", BODY))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Quality flags on the real subset: CUSTOMER_MISSING 533 rows, ZERO_PRICE 6 rows — accepted with flags, "
        "visible in the workbook, never silently repaired.", SMALL))
    story.append(PageBreak())

    # ================= Page 6 — before/after + verification =================
    section(story, "8 · Before / after — the same batch, two pictures")
    story.append(Paragraph(
        "Left: the quality problems found in the raw 2,000-row real batch before any processing. Right: what the "
        "pipeline did with exactly the same batch — every row keeps exactly one disposition and the parts sum to "
        "2,000.", BODY))
    img = Image(str(CHART), width=CONTENT_W, height=CONTENT_W * 0.36)
    story.append(img)
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Reading the pair: the 533 guest-checkout rows are not errors — they are accepted with a CUSTOMER_MISSING flag "
        "and preserved. The 70 exact duplicate rows collapse into the duplicate disposition (34 duplicates + conflicts "
        "arising from overlapping keys). The 42 conflicting keys become a visible review queue instead of a silent "
        "last-write-wins. And rejection is an empty bucket on this clean subset — every defect type has a documented "
        "path, shown on the labeled fixtures.", BODY))
    story.append(Spacer(1, 8))

    section(story, "9 · Verification & honest limits")
    story.append(table(
        ["Verified by execution", "Not verified (documented in LIMITATIONS.md)"],
        [
            ["pytest suite: 13/13 passing — replay idempotency, cross-file duplicates, crash → rollback → retry, "
             "counting contract, amount control, correction audit, conflict queue, unknown currency, multi-error "
             "rejection, no silent null-to-zero, real-subset findings",
             "Native Excel/LibreOffice rendering of the workbooks (build environment had neither; workbooks verified "
             "programmatically with openpyxl) — open once in Excel before client-facing use"],
            ["Real-data demo: 3 batches, counting + amount controls green, zero duplicate logical keys, "
             "conflict queue matches independent profiling",
             "Correction / unknown-currency paths on real data (real source is single-currency and has no revision "
             "field) — proven on labeled synthetic fixtures instead"],
            ["Control queries: all ok = 1 on both stores; workbooks written and structurally verified",
             "Windows/macOS (built and run on Linux only); full 541,909-row single-file ingest (subset + replay "
             "batches executed; a 141,909-row file loaded successfully during development)"],
        ],
        [92, 92],
    ))

    section(story, "10 · Deliverables & how to see everything live")
    story.append(table(
        ["Where", "What you will find"],
        [
            ["PROJECT_WALKTHROUGH.pdf", "this document — the whole story with no tools needed"],
            ["handoff/batch_reconciliation.xlsx", "the real-data reconciliation workbook (7 sheets, read-only)"],
            ["docs/ — project website", "the public one-page site with the same numbers and downloads — "
             "https://fotroslab.github.io/r02-sql-quality-pipeline/"],
            ["README / DATA_CARD / LIMITATIONS / RUNBOOK / HANDOFF", "the written record: provenance, contract, honest limits, exact commands"],
            ["src/ · sql/ · tests/", "the pipeline code, schema and control queries, and the 13-test suite"],
        ],
        [62, 122],
    ))
    story.append(Spacer(1, 6))
    card(story,
         "<b>For the reviewer:</b> the fastest path is the website (one link), then this walkthrough, then the Excel "
         "workbook. To re-verify everything: <font face='Courier' size=8.2>pytest tests/ -q</font> — 13 tests, "
         "under one second.")
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT))
    story.append(Paragraph(
        "Disclosure: self-initiated portfolio concept and planned, self-run demonstration — not a client engagement. "
        "No client names, revenue, deployment, or commercial claims are made anywhere. Real data: UCI Online Retail "
        "(Chen, Sain et al., London South Bank University), CC BY 4.0, DOI 10.24432/C5BW33 — attribution required and "
        "provided. All figures are outputs of runs executed on 2026-11-27 and reproducible from this repository. "
        "Builder: fotroslab — github.com/fotroslab.", SMALL))

    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4, topMargin=14 * mm, bottomMargin=14 * mm,
        leftMargin=15 * mm, rightMargin=15 * mm,
        title="R02 — Project Walkthrough", author="fotroslab",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
