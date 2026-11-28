# DATA CARD

## 1. Real source dataset

| Field | Value |
| --- | --- |
| Dataset | Online Retail (UCI Machine Learning Repository, ID 352) |
| Creators | Daqing Chen, Sai Liang Sain, et al. — London South Bank University |
| License | CC BY 4.0 (attribution required) — https://creativecommons.org/licenses/by/4.0/ |
| DOI | 10.24432/C5BW33 |
| Source page | https://archive.ics.uci.edu/dataset/352/online+retail |
| File downloaded | https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx |
| Downloaded | 2026-11-27 |
| File | `data/raw/online_retail.xlsx` |
| Size | 23,715,344 bytes |
| SHA-256 | `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d` |
| Period | 2010-12-01 08:26 – 2011-12-09 12:50 (UTC, UK online retailer) |
| Rows | 541,909 |
| Columns | InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country |

### Source profile (verified with pandas on the raw file)

- Null `CustomerID`: 135,080 rows (24.9%) — guest checkouts; retained, flagged `CUSTOMER_MISSING`.
- Null `Description`: 1,454 rows.
- Negative `Quantity`: 10,624 rows (cancellation credit notes; `InvoiceNo` prefix `C` on 9,288 rows).
- Zero `UnitPrice`: 2,515 rows — retained, flagged `ZERO_PRICE`.
- Negative `UnitPrice`: 2 rows.
- Currency: single source currency, pound sterling (GBP). No currency column exists in the source; the pipeline tags every row GBP per `configs/pipeline_config.json`.
- Logical key `InvoiceNo + StockCode + InvoiceDate + CustomerID`: 9,688 multi-row groups (20,365 rows), 5,080 groups differing in Quantity, 526 differing in UnitPrice, 10,151 exact full duplicates. This is source-level duplication, not pipeline-created.

## 2. Real-data files derived from the source

| File | Contents | Derivation |
| --- | --- | --- |
| `tests/fixtures/real_subset_2000.csv` | First 2,000 source rows, unchanged values | `df.head(2000)` export to CSV; SHA-256 `bbb959a14b5346091c890bf8fd3e593e568f1f79512cf4bb3976cd7301f9e270`; profile: 533 null CustomerID, 6 zero-price rows, 70 exact-duplicate rows, 42 logical-key conflict groups |
| `data/batches/batch_002_overlap.csv` | Source rows 400–1999 re-exported unchanged (1,600 rows) | Replay slice of the already-loaded range; expected outcome `accepted_new = 0` |
| `data/batches/batch_003_reordered.csv` | Source rows 0–1999 with the 8 columns reversed (2,000 rows) | Column-order change; expected outcome `accepted_new = 0` |

Regenerate both derived files with `python scripts/prepare_demo_batches.py`.
These are transformations of real data, not synthetic data, and are labeled `REAL` in lineage.

## 3. Synthetic fixtures (owner-approved, labeled)

Scope approved by the project owner: **small, labeled, deterministic synthetic fixtures only**, to exercise pipeline paths the real dataset cannot cover. Real-data results and synthetic-fixture results are never mixed: they live in separate databases (`data/demo_real.db`, `data/demo_synthetic.db`) and separate workbooks, and carry `data_origin` = `REAL` vs `SYNTHETIC_FIXTURE`.

| File | Path exercised | Rows |
| --- | --- | --- |
| `tests/fixtures/synthetic_correction.csv` | Allowed revision correction (`revision` 2 supersedes 1) | 3 |
| `tests/fixtures/synthetic_conflict.csv` | Same key, same revision, incompatible payload → conflict queue | 2 |
| `tests/fixtures/synthetic_unknown_currency.csv` | `UNKNOWN_CURRENCY` rejection; UNKNOWN amount bucket | 2 |
| `tests/fixtures/synthetic_schema_drift.csv` | Missing required column → batch fails before load | 0 loaded |
| `tests/fixtures/synthetic_empty.csv` | Empty batch (headers only) | 0 |
| `tests/fixtures/synthetic_multi_error.csv` | One row, several errors → rejected once, all reason codes | 2 |
| `tests/fixtures/synthetic_mixed.csv` | Counting contract on a mixed batch | 6 |

They are hand-authored test inputs with deterministic values; regeneration is deterministic via `python tests/make_fixtures.py`. They are not a dataset, carry no findings about real data, and are never presented as such.

## 4. Data contract (implemented in `configs/pipeline_config.json`)

- **Logical key** (deduplication and conflict identity): `business_key` (InvoiceNo) + `stock_code` + `event_date` (InvoiceDate, ISO-8601) + `customer_id`. Null `CustomerID` is a valid key component (`customer_required=false`).
- **File hash**: SHA-256 fingerprint stored in `batches` for lineage only — never used as a logical key.
- **Payload** (compared for duplicates/conflicts): `quantity`, `unit_price`, `description`, `country`, `signed_amount` (quantity × unit_price).
- **Currency allowlist**: GBP only. Amounts in other currencies are rejected with `UNKNOWN_CURRENCY` and bucketed under currency `UNKNOWN` in control totals.
- **Reason codes**: `MISSING_BUSINESS_KEY`, `INVALID_DATE`, `INVALID_QUANTITY`, `INVALID_UNIT_PRICE`, `UNKNOWN_CURRENCY`. A row with several issues is rejected once with all codes joined by `;`.
- **Accepted-with-flag** (not rejected): `CUSTOMER_MISSING`, `ZERO_PRICE`.
- **Correction rule**: same logical key, higher `revision`, any payload → correction (supersedes stored version; audit trail in `record_history`). Real Online Retail has no revision field; `revision` defaults to 1 for real data.
- **Conflict rule**: same logical key, same-or-lower `revision`, different payload → `conflicted_records` row with `PENDING_REVIEW`; the stored record is never silently overwritten.
- **No silent coercion**: null/unparseable required values are rejected, never null-to-zero.
