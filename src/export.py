"""Reconciliation workbook export.

Read-only report over the SQLite store. The workbook never edits the
database; it exists so a reviewer can verify row counts and amount
control totals against the source files.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .db import connect

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(bold=True, size=13)
MONEY_FORMAT = '#,##0.00'


def _write_sheet(wb, title, headers, rows, widths=None, money_columns=()):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for row in rows:
        ws.append(list(row))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, width in enumerate(widths or [18] * len(headers), start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for col in money_columns:
        for cell in ws[get_column_letter(col)][1:]:
            cell.number_format = MONEY_FORMAT
    return ws


def _fetch(conn, query, params=()):
    return [tuple(row) for row in conn.execute(query, params)]


def export_reconciliation(db_path, out_path, sample_limit=500) -> Path:
    conn = connect(db_path)
    wb = Workbook()
    wb.remove(wb.active)

    readme = wb.create_sheet("README")
    readme.column_dimensions["A"].width = 110
    readme["A1"] = "Batch reconciliation report (read-only)"
    readme["A1"].font = TITLE_FONT
    notes = [
        "Generated from the SQLite store; this workbook does not modify the database.",
        "Counting contract: every source row has exactly one disposition (accepted_new, corrected,",
        "duplicate_skipped, rejected, conflicted). A row with several validation errors is rejected",
        "once with all reason codes joined by ';'.",
        "Amount control: per batch and currency, the disposition partition must sum to the source",
        "parseable total (see control_totals sheet, reconciles flag). Amounts in unlisted currencies",
        "are reported under currency UNKNOWN and excluded from GBP totals.",
        "Logical key: business_key | stock_code | event_date | customer_id. The file hash is a",
        "fingerprint for lineage only; re-ingesting the same file yields duplicates, not new records.",
        "Rows flagged CUSTOMER_MISSING or ZERO_PRICE are accepted with a quality flag, not rejected.",
        "data_origin REAL marks rows derived from the UCI Online Retail dataset (CC BY 4.0);",
        "SYNTHETIC_FIXTURE marks small labeled test fixtures. See DATA_CARD.md and LIMITATIONS.md.",
    ]
    for i, line in enumerate(notes, start=3):
        readme.cell(row=i, column=1, value=line)

    _write_sheet(
        wb, "batch_summary",
        ["batch_id", "source_file", "data_origin", "status", "source_rows", "accepted_new", "corrected",
         "duplicate_skipped", "rejected", "conflicted", "disposition_rows", "counts_match"],
        _fetch(conn, "SELECT * FROM v_batch_summary ORDER BY batch_id"),
        widths=[16, 34, 16, 14, 12, 13, 11, 16, 10, 11, 15, 13],
    )
    _write_sheet(
        wb, "control_totals",
        ["batch_id", "currency", "source_parseable_total", "accepted_total", "corrected_total",
         "duplicate_total", "conflicted_total", "rejected_total", "partition_total", "reconciles"],
        _fetch(conn, "SELECT * FROM v_reconciliation ORDER BY batch_id, currency"),
        widths=[16, 10, 20, 15, 14, 14, 15, 13, 15, 11],
        money_columns=(3, 4, 5, 6, 7, 8, 9),
    )
    _write_sheet(
        wb, "disposition_totals",
        ["disposition", "rows"],
        _fetch(conn, "SELECT * FROM v_disposition_totals ORDER BY rows DESC"),
        widths=[20, 14],
    )
    _write_sheet(
        wb, "quality_flags",
        ["flag", "rows"],
        _fetch(conn, "SELECT * FROM v_quality_flag_totals"),
        widths=[20, 14],
    )
    _write_sheet(
        wb, "rejected_sample",
        ["batch_id", "source_row_id", "business_key", "stock_code", "event_date", "reason_codes", "raw_row"],
        _fetch(conn, "SELECT batch_id, source_row_id, business_key, stock_code, event_date, reason_codes, raw_row"
                     " FROM rejected_records ORDER BY batch_id, source_row_id LIMIT ?", (sample_limit,)),
        widths=[16, 14, 14, 12, 20, 44, 80],
    )
    _write_sheet(
        wb, "conflicts_sample",
        ["batch_id", "source_row_id", "business_key", "stock_code", "reason", "status", "incoming_payload", "stored_payload"],
        _fetch(conn, "SELECT batch_id, source_row_id, business_key, stock_code, reason, status, incoming_payload, stored_payload"
                     " FROM conflicted_records ORDER BY batch_id, source_row_id LIMIT ?", (sample_limit,)),
        widths=[16, 14, 14, 12, 16, 16, 60, 60],
    )

    conn.close()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Export the batch reconciliation workbook from the SQLite store.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--sample-limit", type=int, default=500)
    args = parser.parse_args(argv)
    out = export_reconciliation(args.db, args.out, args.sample_limit)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
