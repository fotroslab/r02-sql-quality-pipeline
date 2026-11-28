# LIMITATIONS & VERIFICATION STATUS

Written to be honest about what was executed and verified in the build
environment (Linux sandbox, Python 3.13.18, pandas 2.2.3, openpyxl 3.1.5,
pytest 9.0.3) versus what was not.

## What was executed and verified

- `pytest tests/ -q` — 13/13 passed on 2026-11-27 (run time ≈ 0.9 s).
- Real-data demo ingestion of 3 batches (5,600 source rows total) into
  `data/demo_real.db`; counting contract (`counts_match = 1`) and amount
  control (`reconciles = 1`) verified for every batch via
  `sql/control_queries.sql`.
- Replay idempotency at scale: both replay batches produced
  `accepted_new = 0` (1,917 accepted rows / £37,381.61 unchanged).
- Labeled synthetic fixtures ingested into a separate store
  (`data/demo_synthetic.db`), exercising correction, conflict, unknown
  currency, schema drift, empty batch, and multi-error counting paths.
- Excel workbooks written and structurally verified with openpyxl
  (sheet names, row counts, sample cells): `handoff/batch_reconciliation.xlsx`,
  `handoff/synthetic_demo_reconciliation.xlsx`.

## Not verified / environment gaps

- **No native Excel or LibreOffice rendering check.** Neither Excel nor
  LibreOffice was available in the build environment; workbooks were verified
  programmatically (openpyxl), not visually. Open them once in Excel and spot
  check before client-facing use (checklist in HANDOFF.md).
- **No PDF→PNG rasterization check.** No poppler/PyMuPDF rendering of the
  overview PDF was performed in the build environment beyond generation.
- **No multi-currency real data.** The real source is single-currency (GBP
  sterling). The `UNKNOWN_CURRENCY` and `UNKNOWN` bucket paths are proven only
  on labeled synthetic fixtures.
- **No revision-correction path in real data.** Real Online Retail has no
  revision field; corrections (revision supersedion, `record_history`
  SUPERSEDED/CORRECTION audit) are proven only on labeled synthetic fixtures.
- **Windows/macOS untested.** Paths and commands were exercised on Linux only.

## Design scope notes (not defects, but know them)

- **Conflict events are per-batch facts.** Replaying a batch re-records a
  conflict event for each conflicting row (146 events over 42 distinct keys in
  the demo), while `accepted_records` never grows. Deduplicate by
  `logical_key` when reviewing the queue.
- **Quality flag totals are per-batch event counts** (`quality_flags`), not
  distinct-row lifetime counts.
- **SQLite is single-writer.** Ingestion uses `BEGIN IMMEDIATE`; concurrent
  writers are serialized, which is correct for a local batch tool but not a
  server-grade concurrency model.
- **Scale ceiling.** The demo exercised 141,909-row and 50,000-row files during
  development; the full 541,909-row source was profiled but not ingested whole.
  No performance claims beyond these executions.
- **In-memory duplicate detection** loads the accepted-key index into memory;
  it is sized for spreadsheet-scale batches, not billions of rows.
- **Amounts are computed, not audited against an external finance system.**
  `signed_amount = quantity × unit_price` as parsed; controls reconcile
  internal consistency only.
- **Power BI is out of MVP scope by design.** The output contract is defined;
  no `.pbix` file exists. Its absence is not a pipeline failure.
- **No deployment, scheduler, cloud, or service layer.** This is a local,
  repeatable command-line tool by specification.

## Data integrity guarantees actually enforced

- Unique index on `accepted_records.logical_key` (hard DB guarantee against
  duplicate logical rows; verified `duplicate_logical_keys = 0`).
- Single-transaction commit with full rollback (`ROLLED_BACK` batch status,
  tested by the crash hook).
- Every source row has exactly one lineage disposition (verified per batch).
- No silent null-to-zero coercion (tested).
- Real vs synthetic separation by `data_origin` labels, separate databases and
  separate workbooks (verified).
