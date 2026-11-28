"""Batch ingestion: spreadsheet file -> validated, deduplicated SQL records.

Stages: intake (hash + schema check) -> validate -> disposition ->
commit (single transaction) -> reconciliation export.

Guarantees:
- Re-ingesting the same file never creates duplicate logical records.
  The file hash is a fingerprint for lineage, not the deduplication key;
  the logical key is (business_key, stock_code, event_date, customer_id).
- A batch either commits completely or rolls back completely.
- Every source row receives exactly one disposition, so row counts and
  amount control totals always reconcile with the source file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .db import connect, init_schema
from .validation import SchemaDriftError, validate_frame

CONFIG_PATH = Path(__file__).resolve().parent.parent / "configs" / "pipeline_config.json"


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, engine="openpyxl")
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError(f"Unsupported file type: {path.suffix} (expected .xlsx or .csv)")


def make_logical_key(record: dict) -> str:
    return "\x1f".join(
        [
            record["business_key"],
            record["stock_code"],
            record["event_date"],
            record["customer_id"] or "",
        ]
    )


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _next_batch_id(conn) -> str:
    row = conn.execute("SELECT COUNT(*) AS n FROM batches").fetchone()
    return f"B-{datetime.now(timezone.utc):%Y%m%d}-{row['n'] + 1:03d}"


def _record_failed_batch(db_path, batch_id, file_path, file_hash, origin, currency, status, received_at, source_rows=0, note=None):
    conn = connect(db_path)
    init_schema(conn)
    conn.execute(
        "INSERT INTO batches (batch_id, source_file, file_hash, data_origin, currency, status, received_at, source_rows, note)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (batch_id, file_path.name, file_hash, origin, currency, status, received_at, source_rows, note),
    )
    conn.close()


def _payload_dict(rec: dict) -> dict:
    return {
        "quantity": rec["quantity"],
        "unit_price": rec["unit_price"],
        "description": rec["description"],
        "country": rec["country"],
        "signed_amount": rec["signed_amount"],
        "revision": rec["revision"],
    }


def _accepted_tuple(rec: dict, batch_id: str, received_at: str) -> tuple:
    return (
        make_logical_key(rec), rec["business_key"], rec["stock_code"], rec["event_date"], rec["customer_id"] or None,
        rec["quantity"], rec["unit_price"], rec["signed_amount"], rec["currency"], rec["description"],
        rec["country"], rec["revision"], batch_id, rec["source_row_id"],
        ";".join(rec["quality_flags"]) or None, received_at,
    )


def _commit_rows(conn, batch_id, valid, rejected, allowed_currencies, received_at, simulate_crash=False) -> dict:
    existing = {}
    for row in conn.execute(
        "SELECT logical_key, quantity, unit_price, description, country, signed_amount, revision"
        " FROM accepted_records"
    ):
        existing[row["logical_key"]] = {
            "quantity": row["quantity"],
            "unit_price": row["unit_price"],
            "description": row["description"],
            "country": row["country"],
            "signed_amount": row["signed_amount"],
            "revision": row["revision"],
        }

    counts = {"accepted_new": 0, "corrected": 0, "duplicate_skipped": 0, "rejected": 0, "conflicted": 0}
    totals = {}

    def bucket(currency: str) -> dict:
        key = currency if currency in allowed_currencies else "UNKNOWN"
        return totals.setdefault(
            key,
            {"source": 0.0, "accepted": 0.0, "corrected": 0.0, "duplicate": 0.0, "conflicted": 0.0, "rejected": 0.0},
        )

    flag_counts = {}
    lineage_rows, history_rows, rejected_rows, conflict_rows = [], [], [], []
    pending_accepted = {}  # logical_key -> row tuple; inserted at the end of the batch

    for rec in valid:
        key = make_logical_key(rec)
        b = bucket(rec["currency"])
        b["source"] += rec["signed_amount"]
        payload = (rec["quantity"], rec["unit_price"], rec["description"], rec["country"], rec["signed_amount"])
        stored = existing.get(key)
        stored_payload = None
        if stored is not None:
            stored_payload = (
                stored["quantity"],
                stored["unit_price"],
                stored["description"],
                stored["country"],
                stored["signed_amount"],
            )

        if stored is None:
            counts["accepted_new"] += 1
            b["accepted"] += rec["signed_amount"]
            pending_accepted[key] = _accepted_tuple(rec, batch_id, received_at)
            history_rows.append(
                (key, batch_id, rec["source_row_id"], rec["revision"], rec["quantity"], rec["unit_price"], rec["signed_amount"], "NEW", received_at)
            )
            existing[key] = _payload_dict(rec)
            lineage_rows.append((batch_id, rec["source_row_id"], key, "ACCEPTED_NEW", received_at))
        elif stored_payload == payload:
            counts["duplicate_skipped"] += 1
            b["duplicate"] += rec["signed_amount"]
            lineage_rows.append((batch_id, rec["source_row_id"], key, "DUPLICATE_SKIPPED", received_at))
        elif rec["revision"] > stored["revision"]:
            counts["corrected"] += 1
            b["corrected"] += rec["signed_amount"]
            history_rows.append(
                (key, batch_id, rec["source_row_id"], stored["revision"], stored["quantity"], stored["unit_price"], stored["signed_amount"], "SUPERSEDED", received_at)
            )
            corrected_tuple = _accepted_tuple(rec, batch_id, received_at)
            if key in pending_accepted:
                # Still pending in this batch: replace the pending tuple.
                pending_accepted[key] = corrected_tuple
            else:
                # Committed in an earlier batch: update the current version
                # in place; record_history keeps the superseded values.
                conn.execute(
                    "UPDATE accepted_records SET business_key = ?, stock_code = ?, event_date = ?, customer_id = ?,"
                    " quantity = ?, unit_price = ?, signed_amount = ?, currency = ?, description = ?, country = ?,"
                    " revision = ?, batch_id = ?, source_row_id = ?, quality_flags = ?, created_at = ?"
                    " WHERE logical_key = ?",
                    corrected_tuple[1:] + (key,),
                )
            history_rows.append(
                (key, batch_id, rec["source_row_id"], rec["revision"], rec["quantity"], rec["unit_price"], rec["signed_amount"], "CORRECTION", received_at)
            )
            existing[key] = _payload_dict(rec)
            lineage_rows.append((batch_id, rec["source_row_id"], key, "CORRECTED", received_at))
        else:
            counts["conflicted"] += 1
            b["conflicted"] += rec["signed_amount"]
            conflict_rows.append(
                (
                    batch_id, rec["source_row_id"], key, rec["business_key"], rec["stock_code"],
                    json.dumps(_payload_dict(rec), ensure_ascii=False),
                    json.dumps(stored, ensure_ascii=False),
                    "PAYLOAD_MISMATCH", "PENDING_REVIEW", received_at,
                )
            )
            lineage_rows.append((batch_id, rec["source_row_id"], key, "CONFLICTED", received_at))

        for flag in rec["quality_flags"]:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1

    for rej in rejected:
        counts["rejected"] += 1
        if rej["amount_for_control"] is not None:
            b = bucket(rej["currency"])
            b["source"] += rej["amount_for_control"]
            b["rejected"] += rej["amount_for_control"]
        rejected_rows.append(
            (
                batch_id, rej["source_row_id"], rej["business_key"] or None, rej["stock_code"] or None,
                rej["event_date"] or None, rej["reason_codes"], rej["raw_row"], received_at,
            )
        )
        lineage_rows.append((batch_id, rej["source_row_id"], None, "REJECTED", received_at))

    conn.executemany(
        "INSERT INTO accepted_records (logical_key, business_key, stock_code, event_date, customer_id, quantity,"
        " unit_price, signed_amount, currency, description, country, revision, batch_id, source_row_id,"
        " quality_flags, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        list(pending_accepted.values()),
    )
    conn.executemany(
        "INSERT INTO record_history (logical_key, batch_id, source_row_id, revision, quantity, unit_price,"
        " signed_amount, change_type, recorded_at) VALUES (?,?,?,?,?,?,?,?,?)",
        history_rows,
    )
    conn.executemany(
        "INSERT INTO rejected_records (batch_id, source_row_id, business_key, stock_code, event_date,"
        " reason_codes, raw_row, recorded_at) VALUES (?,?,?,?,?,?,?,?)",
        rejected_rows,
    )
    conn.executemany(
        "INSERT INTO conflicted_records (batch_id, source_row_id, logical_key, business_key, stock_code,"
        " incoming_payload, stored_payload, reason, status, recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        conflict_rows,
    )
    conn.executemany(
        "INSERT INTO lineage (batch_id, source_row_id, logical_key, disposition, recorded_at) VALUES (?,?,?,?,?)",
        lineage_rows,
    )
    conn.executemany(
        "INSERT INTO quality_flags (batch_id, flag, row_count) VALUES (?,?,?)",
        [(batch_id, flag, n) for flag, n in flag_counts.items()],
    )
    for currency, t in totals.items():
        partition = t["accepted"] + t["corrected"] + t["duplicate"] + t["conflicted"] + t["rejected"]
        reconciles = 1 if abs(partition - t["source"]) < 0.005 else 0
        conn.execute(
            "INSERT INTO control_totals (batch_id, currency, source_parseable_total, accepted_total, corrected_total,"
            " duplicate_total, conflicted_total, rejected_total, reconciles) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                batch_id, currency, round(t["source"], 2), round(t["accepted"], 2), round(t["corrected"], 2),
                round(t["duplicate"], 2), round(t["conflicted"], 2), round(t["rejected"], 2), reconciles,
            ),
        )
    conn.execute(
        "UPDATE batches SET accepted_new = ?, corrected = ?, duplicate_skipped = ?, rejected = ?, conflicted = ?"
        " WHERE batch_id = ?",
        (counts["accepted_new"], counts["corrected"], counts["duplicate_skipped"], counts["rejected"], counts["conflicted"], batch_id),
    )

    if simulate_crash:
        raise RuntimeError("Simulated crash before commit (test hook)")

    return counts


def ingest_file(db_path, file_path, origin="REAL", config=None, simulate_crash=False) -> dict:
    config = config or load_config()
    file_path = Path(file_path)
    file_hash = sha256_of(file_path)
    received_at = _utcnow()

    conn = connect(db_path)
    init_schema(conn)
    batch_id = _next_batch_id(conn)
    conn.close()

    try:
        frame = read_source(file_path)
    except Exception as exc:
        _record_failed_batch(db_path, batch_id, file_path, file_hash, origin, config["currency"], "UNREADABLE_FILE", received_at, note=str(exc))
        return {"batch_id": batch_id, "status": "UNREADABLE_FILE", "error": str(exc)}

    try:
        valid, rejected = validate_frame(frame, config)
    except SchemaDriftError as exc:
        _record_failed_batch(db_path, batch_id, file_path, file_hash, origin, config["currency"], "FAILED_SCHEMA", received_at, note=str(exc))
        return {"batch_id": batch_id, "status": "FAILED_SCHEMA", "error": str(exc)}

    source_rows = len(frame)
    if source_rows == 0:
        _record_failed_batch(db_path, batch_id, file_path, file_hash, origin, config["currency"], "EMPTY", received_at)
        return {"batch_id": batch_id, "status": "EMPTY", "source_rows": 0}

    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "INSERT INTO batches (batch_id, source_file, file_hash, data_origin, currency, status, received_at, source_rows)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (batch_id, file_path.name, file_hash, origin, config["currency"], "COMMITTED", received_at, source_rows),
        )
        counts = _commit_rows(conn, batch_id, valid, rejected, set(config["allowed_currencies"]), received_at, simulate_crash)
        conn.execute("COMMIT")
    except Exception as exc:
        conn.rollback()
        conn.close()
        _record_failed_batch(db_path, batch_id, file_path, file_hash, origin, config["currency"], "ROLLED_BACK", received_at, source_rows=source_rows, note=str(exc))
        return {"batch_id": batch_id, "status": "ROLLED_BACK", "error": str(exc), "source_rows": source_rows}
    conn.close()

    result = {"batch_id": batch_id, "status": "COMMITTED", "source_rows": source_rows, "file_hash": file_hash}
    result.update(counts)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Ingest a spreadsheet batch into the quality-controlled SQLite store.")
    parser.add_argument("--db", required=True, help="Path to the SQLite database file.")
    parser.add_argument("--file", required=True, help="Path to the source .xlsx or .csv file.")
    parser.add_argument("--origin", default="REAL", choices=["REAL", "SYNTHETIC_FIXTURE"], help="Data origin label recorded in lineage.")
    parser.add_argument("--config", default=str(CONFIG_PATH), help="Path to the pipeline config JSON.")
    args = parser.parse_args(argv)

    config = load_config(Path(args.config))
    result = ingest_file(args.db, args.file, origin=args.origin, config=config)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "COMMITTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
