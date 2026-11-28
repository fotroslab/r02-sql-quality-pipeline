"""Generate the small labeled SYNTHETIC test fixtures.

These hand-authored, deterministic fixtures exist only to exercise
pipeline paths that the real UCI Online Retail dataset cannot cover
(corrections with a revision bump, unknown currency, schema drift,
empty batch, multi-error rows). They are test inputs, not a dataset,
and are never mixed into real-data findings. Owner approval for this
scope was recorded before the build (see README.md).

Run: python tests/make_fixtures.py
"""
from __future__ import annotations

import csv
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"

COLUMNS = [
    "InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
    "UnitPrice", "CustomerID", "Country", "Currency", "Revision",
]


def _write(name: str, columns: list, rows: list) -> None:
    path = FIXTURE_DIR / name
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {path}")


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

    # Correction: same logical key, higher revision, changed quantity.
    _write("synthetic_correction.csv", COLUMNS, [
        {"InvoiceNo": 900001, "StockCode": "ITEM-A", "Description": "Test item A", "Quantity": 6,
         "InvoiceDate": "2011-01-05 09:00:00", "UnitPrice": 2.55, "CustomerID": 10001,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900002, "StockCode": "ITEM-B", "Description": "Test item B", "Quantity": 4,
         "InvoiceDate": "2011-01-05 09:05:00", "UnitPrice": 3.39, "CustomerID": 10002,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900001, "StockCode": "ITEM-A", "Description": "Test item A", "Quantity": 8,
         "InvoiceDate": "2011-01-05 09:00:00", "UnitPrice": 2.55, "CustomerID": 10001,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 2},
    ])

    # Conflict: same logical key, different quantity, same revision.
    _write("synthetic_conflict.csv", COLUMNS, [
        {"InvoiceNo": 900101, "StockCode": "ITEM-C", "Description": "Test item C", "Quantity": 6,
         "InvoiceDate": "2011-01-06 10:00:00", "UnitPrice": 1.99, "CustomerID": 10003,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900101, "StockCode": "ITEM-C", "Description": "Test item C", "Quantity": 9,
         "InvoiceDate": "2011-01-06 10:00:00", "UnitPrice": 1.99, "CustomerID": 10003,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
    ])

    # Unknown currency: one GBP row, one EUR row (EUR is not allowlisted).
    _write("synthetic_unknown_currency.csv", COLUMNS, [
        {"InvoiceNo": 900201, "StockCode": "ITEM-D", "Description": "Test item D", "Quantity": 2,
         "InvoiceDate": "2011-01-07 11:00:00", "UnitPrice": 5.00, "CustomerID": 10004,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900202, "StockCode": "ITEM-E", "Description": "Test item E", "Quantity": 3,
         "InvoiceDate": "2011-01-07 11:05:00", "UnitPrice": 7.50, "CustomerID": 10005,
         "Country": "Germany", "Currency": "EUR", "Revision": 1},
    ])

    # Schema drift: UnitPrice column missing entirely.
    _write("synthetic_schema_drift.csv",
           [c for c in COLUMNS if c != "UnitPrice"], [
               {"InvoiceNo": 900301, "StockCode": "ITEM-F", "Description": "Test item F", "Quantity": 1,
                "InvoiceDate": "2011-01-08 12:00:00", "CustomerID": 10006,
                "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
               {"InvoiceNo": 900302, "StockCode": "ITEM-G", "Description": "Test item G", "Quantity": 2,
                "InvoiceDate": "2011-01-08 12:05:00", "CustomerID": 10007,
                "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
           ])

    # Empty batch: header only.
    _write("synthetic_empty.csv", COLUMNS, [])

    # Multi-error row: missing business key, invalid date, negative price.
    _write("synthetic_multi_error.csv", COLUMNS, [
        {"InvoiceNo": "", "StockCode": "ITEM-H", "Description": "Test item H", "Quantity": 2,
         "InvoiceDate": "not-a-date", "UnitPrice": -1.00, "CustomerID": 10008,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900401, "StockCode": "ITEM-I", "Description": "Test item I", "Quantity": 1,
         "InvoiceDate": "2011-01-09 13:00:00", "UnitPrice": 4.25, "CustomerID": 10009,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
    ])

    # Mixed batch for the counting-contract and amount-control tests.
    _write("synthetic_mixed.csv", COLUMNS, [
        {"InvoiceNo": 900501, "StockCode": "ITEM-J", "Description": "Test item J", "Quantity": 2,
         "InvoiceDate": "2011-01-10 14:00:00", "UnitPrice": 10.00, "CustomerID": 10010,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900502, "StockCode": "ITEM-K", "Description": "Test item K", "Quantity": 3,
         "InvoiceDate": "2011-01-10 14:05:00", "UnitPrice": 5.00, "CustomerID": 10011,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900501, "StockCode": "ITEM-J", "Description": "Test item J", "Quantity": 2,
         "InvoiceDate": "2011-01-10 14:00:00", "UnitPrice": 10.00, "CustomerID": 10010,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900502, "StockCode": "ITEM-K", "Description": "Test item K", "Quantity": 7,
         "InvoiceDate": "2011-01-10 14:05:00", "UnitPrice": 5.00, "CustomerID": 10011,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900503, "StockCode": "ITEM-L", "Description": "Test item L", "Quantity": 1,
         "InvoiceDate": "bad-date", "UnitPrice": 9.99, "CustomerID": 10012,
         "Country": "United Kingdom", "Currency": "GBP", "Revision": 1},
        {"InvoiceNo": 900504, "StockCode": "ITEM-M", "Description": "Test item M", "Quantity": 4,
         "InvoiceDate": "2011-01-10 14:10:00", "UnitPrice": 2.50, "CustomerID": 10013,
         "Country": "Germany", "Currency": "EUR", "Revision": 1},
    ])


if __name__ == "__main__":
    main()
