"""Row cleaning and validation.

Each rule maps to a stable reason code. A row with several problems is
rejected once, with all applicable reason codes joined by ';', so row
counts never double-count a multi-error row. Nulls are never silently
converted to zero: unparseable values are rejected with a reason code.
"""
from __future__ import annotations

import json

import pandas as pd


class SchemaDriftError(ValueError):
    """Raised when a source file is missing required columns."""


def _clean_id(value) -> str:
    """Normalize an identifier cell to a stripped string ('' when missing)."""
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    text = str(value).strip()
    return "" if text.lower() in {"nan", "nat", "none"} else text


def _clean_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in {"nan", "nat", "none"} else text


def validate_frame(frame: pd.DataFrame, config: dict):
    """Split a raw source frame into (valid_records, rejected_records).

    valid_records: list of dicts ready for disposition.
    rejected_records: list of dicts with reason codes and the raw row.
    """
    missing = [c for c in config["required_columns"] if c not in frame.columns]
    if missing:
        raise SchemaDriftError(f"Missing required columns: {', '.join(missing)}")

    has_currency = "Currency" in frame.columns
    has_revision = "Revision" in frame.columns
    allowed = set(config["allowed_currencies"])

    dates = pd.to_datetime(frame["InvoiceDate"], errors="coerce", format="mixed").to_numpy()
    quantities = pd.to_numeric(frame["Quantity"], errors="coerce").to_numpy()
    prices = pd.to_numeric(frame["UnitPrice"], errors="coerce").to_numpy()

    valid, rejected = [], []
    for position, row in enumerate(frame.to_dict("records"), start=1):
        reasons = []

        business_key = _clean_id(row.get("InvoiceNo"))
        if not business_key:
            reasons.append("MISSING_BUSINESS_KEY")
        stock_code = _clean_id(row.get("StockCode"))
        if not stock_code:
            reasons.append("MISSING_STOCK_CODE")

        event_ts = dates[position - 1]
        if pd.isna(event_ts):
            reasons.append("INVALID_DATE")

        quantity = quantities[position - 1]
        if pd.isna(quantity) or float(quantity) != int(float(quantity)):
            reasons.append("INVALID_QUANTITY")

        unit_price = prices[position - 1]
        if pd.isna(unit_price) or float(unit_price) < 0:
            reasons.append("INVALID_UNIT_PRICE")

        currency = _clean_text(row.get("Currency")) if has_currency else config["currency"]
        if not currency:
            currency = config["currency"]
        if currency not in allowed:
            reasons.append("UNKNOWN_CURRENCY")

        revision = 1
        if has_revision:
            rev = pd.to_numeric(row.get("Revision"), errors="coerce")
            if pd.isna(rev):
                reasons.append("INVALID_REVISION")
            else:
                revision = int(rev)

        customer_id = _clean_id(row.get("CustomerID"))
        flags = []
        if not customer_id:
            if config.get("customer_required"):
                reasons.append("MISSING_CUSTOMER")
            else:
                flags.append("CUSTOMER_MISSING")
        if not pd.isna(unit_price) and float(unit_price) == 0:
            flags.append("ZERO_PRICE")

        amount_for_control = None
        if not pd.isna(quantity) and not pd.isna(unit_price):
            amount_for_control = round(float(quantity) * float(unit_price), 2)

        if reasons:
            rejected.append(
                {
                    "source_row_id": position,
                    "business_key": business_key,
                    "stock_code": stock_code,
                    "event_date": "" if pd.isna(event_ts) else pd.Timestamp(event_ts).strftime("%Y-%m-%d %H:%M:%S"),
                    "currency": currency,
                    "reason_codes": ";".join(reasons),
                    "raw_row": json.dumps({k: _clean_text(v) for k, v in row.items()}, ensure_ascii=False),
                    "amount_for_control": amount_for_control,
                }
            )
            continue

        qty = int(float(quantity))
        price = round(float(unit_price), 2)
        valid.append(
            {
                "source_row_id": position,
                "business_key": business_key,
                "stock_code": stock_code,
                "event_date": pd.Timestamp(event_ts).strftime("%Y-%m-%d %H:%M:%S"),
                "customer_id": customer_id,
                "quantity": qty,
                "unit_price": price,
                "signed_amount": round(qty * price, 2),
                "currency": currency,
                "description": _clean_text(row.get("Description")),
                "country": _clean_text(row.get("Country")),
                "revision": revision,
                "quality_flags": flags,
            }
        )
    return valid, rejected
