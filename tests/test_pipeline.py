"""Acceptance tests for the R02 SQL batch quality pipeline.

Real-data tests use tests/fixtures/real_subset_2000.csv, a documented
2,000-row subset of the UCI Online Retail dataset (CC BY 4.0).
Synthetic tests use the small labeled fixtures in the same folder
(see FIXTURES_README.md); they never contribute to real-data findings.
"""
from pathlib import Path

import pandas as pd
import pytest

from src.db import connect
from src.ingest import ingest_file, load_config, sha256_of

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REAL_SUBSET = FIXTURES / "real_subset_2000.csv"
CONFIG = load_config()


@pytest.fixture()
def db_path(tmp_path):
    return tmp_path / "test_pipeline.db"


def _count(db_path, query, params=()):
    conn = connect(db_path)
    try:
        return conn.execute(query, params).fetchone()[0]
    finally:
        conn.close()


def _rows(db_path, query, params=()):
    conn = connect(db_path)
    try:
        return [dict(r) for r in conn.execute(query, params)]
    finally:
        conn.close()


def test_replay_is_idempotent(db_path):
    first = ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG)
    assert first["status"] == "COMMITTED"
    accepted_after_first = _count(db_path, "SELECT COUNT(*) FROM accepted_records")
    assert accepted_after_first > 0

    second = ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG)
    assert second["status"] == "COMMITTED"
    assert second["accepted_new"] == 0
    assert second["corrected"] == 0
    assert second["duplicate_skipped"] + second["conflicted"] == 2000
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") == accepted_after_first

    totals = _rows(db_path, "SELECT * FROM control_totals WHERE batch_id = ?", (second["batch_id"],))
    assert totals[0]["accepted_total"] == 0
    assert totals[0]["reconciles"] == 1

    summary = _rows(db_path, "SELECT * FROM v_batch_summary ORDER BY batch_id")
    assert all(s["counts_match"] == 1 for s in summary)

    batch = _rows(db_path, "SELECT file_hash FROM batches WHERE batch_id = ?", (second["batch_id"],))[0]
    assert batch["file_hash"] == sha256_of(REAL_SUBSET)


def test_cross_file_duplicate_with_reordered_columns(db_path, tmp_path):
    ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG)
    accepted_before = _count(db_path, "SELECT COUNT(*) FROM accepted_records")

    frame = pd.read_csv(REAL_SUBSET)
    reordered = frame[list(reversed(frame.columns))]
    other_file = tmp_path / "same_rows_other_file.csv"
    reordered.to_csv(other_file, index=False)

    result = ingest_file(db_path, other_file, origin="REAL", config=CONFIG)
    assert result["status"] == "COMMITTED"
    assert result["accepted_new"] == 0
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") == accepted_before


def test_empty_batch(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_empty.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["status"] == "EMPTY"
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") == 0
    assert _count(db_path, "SELECT COUNT(*) FROM lineage") == 0


def test_schema_drift_rejected_without_loading(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_schema_drift.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["status"] == "FAILED_SCHEMA"
    assert "UnitPrice" in result["error"]
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") == 0
    assert _count(db_path, "SELECT COUNT(*) FROM lineage") == 0


def test_crash_rolls_back_and_retry_succeeds(db_path):
    crashed = ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG, simulate_crash=True)
    assert crashed["status"] == "ROLLED_BACK"
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") == 0
    assert _count(db_path, "SELECT COUNT(*) FROM lineage") == 0
    assert _count(db_path, "SELECT COUNT(*) FROM batches WHERE status = 'ROLLED_BACK'") == 1

    retried = ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG)
    assert retried["status"] == "COMMITTED"
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records") > 0


def test_counting_contract_mixed_batch(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_mixed.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["status"] == "COMMITTED"
    assert result["source_rows"] == 6
    assert result["accepted_new"] == 2
    assert result["duplicate_skipped"] == 1
    assert result["conflicted"] == 1
    assert result["rejected"] == 2
    assert _count(db_path, "SELECT COUNT(*) FROM lineage") == 6
    summary = _rows(db_path, "SELECT * FROM v_batch_summary")[0]
    assert summary["counts_match"] == 1


def test_amount_control_reconciles_mixed_batch(db_path):
    ingest_file(db_path, FIXTURES / "synthetic_mixed.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    totals = {r["currency"]: r for r in _rows(db_path, "SELECT * FROM control_totals")}
    gbp = totals["GBP"]
    assert gbp["source_parseable_total"] == pytest.approx(99.99)
    assert gbp["accepted_total"] == pytest.approx(35.00)
    assert gbp["duplicate_total"] == pytest.approx(20.00)
    assert gbp["conflicted_total"] == pytest.approx(35.00)
    assert gbp["rejected_total"] == pytest.approx(9.99)
    assert gbp["reconciles"] == 1
    unknown = totals["UNKNOWN"]
    assert unknown["source_parseable_total"] == pytest.approx(10.00)
    assert unknown["rejected_total"] == pytest.approx(10.00)
    assert unknown["accepted_total"] == 0
    assert unknown["reconciles"] == 1


def test_correction_with_higher_revision(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_correction.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["accepted_new"] == 2
    assert result["corrected"] == 1

    accepted = _rows(db_path, "SELECT * FROM accepted_records WHERE business_key = '900001'")[0]
    assert accepted["quantity"] == 8
    assert accepted["revision"] == 2

    history = _rows(
        db_path,
        "SELECT change_type, revision FROM record_history WHERE logical_key LIKE '900001%' ORDER BY id",
    )
    types = [h["change_type"] for h in history]
    assert types == ["NEW", "SUPERSEDED", "CORRECTION"]

    totals = _rows(db_path, "SELECT * FROM control_totals WHERE currency = 'GBP'")[0]
    assert totals["corrected_total"] == pytest.approx(20.40)
    assert totals["reconciles"] == 1


def test_conflict_same_key_same_revision_goes_to_review(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_conflict.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["accepted_new"] == 1
    assert result["conflicted"] == 1

    conflict = _rows(db_path, "SELECT * FROM conflicted_records")[0]
    assert conflict["status"] == "PENDING_REVIEW"
    assert conflict["reason"] == "PAYLOAD_MISMATCH"

    accepted = _rows(db_path, "SELECT * FROM accepted_records")[0]
    assert accepted["quantity"] == 6  # stored record unchanged


def test_unknown_currency_rejected_and_excluded_from_totals(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_unknown_currency.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["accepted_new"] == 1
    assert result["rejected"] == 1

    rejected = _rows(db_path, "SELECT * FROM rejected_records")[0]
    assert rejected["reason_codes"] == "UNKNOWN_CURRENCY"

    totals = {r["currency"]: r for r in _rows(db_path, "SELECT * FROM control_totals")}
    assert totals["GBP"]["accepted_total"] == pytest.approx(10.00)
    assert totals["UNKNOWN"]["rejected_total"] == pytest.approx(22.50)


def test_multi_error_row_rejected_once_with_all_reason_codes(db_path):
    result = ingest_file(db_path, FIXTURES / "synthetic_multi_error.csv", origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["rejected"] == 1
    assert result["accepted_new"] == 1

    rejected = _rows(db_path, "SELECT * FROM rejected_records")
    assert len(rejected) == 1
    codes = rejected[0]["reason_codes"].split(";")
    assert codes == ["MISSING_BUSINESS_KEY", "INVALID_DATE", "INVALID_UNIT_PRICE"]


def test_null_quantity_rejected_not_silently_zeroed(db_path, tmp_path):
    path = tmp_path / "null_quantity.csv"
    path.write_text(
        "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
        "900601,ITEM-N,Test item N,,2011-01-11 15:00:00,3.00,10014,United Kingdom\n",
        encoding="utf-8",
    )
    result = ingest_file(db_path, path, origin="SYNTHETIC_FIXTURE", config=CONFIG)
    assert result["rejected"] == 1
    assert result["accepted_new"] == 0
    rejected = _rows(db_path, "SELECT * FROM rejected_records")[0]
    assert rejected["reason_codes"] == "INVALID_QUANTITY"
    assert _count(db_path, "SELECT COUNT(*) FROM accepted_records WHERE quantity = 0") == 0


def test_real_subset_quality_findings(db_path):
    result = ingest_file(db_path, REAL_SUBSET, origin="REAL", config=CONFIG)
    assert result["status"] == "COMMITTED"
    assert result["accepted_new"] + result["duplicate_skipped"] + result["conflicted"] == 2000
    assert result["rejected"] == 0
    assert result["duplicate_skipped"] > 0  # exact duplicate lines exist in the real source
    assert result["conflicted"] > 0  # same invoice/item with differing quantities in the real source

    flags = {r["flag"]: r["rows"] for r in _rows(db_path, "SELECT * FROM v_quality_flag_totals")}
    assert flags["CUSTOMER_MISSING"] == 533  # guest checkouts in the first 2,000 real rows
    assert flags["ZERO_PRICE"] == 6
