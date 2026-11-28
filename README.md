# R02 — Spreadsheet-to-SQL Batch Quality Pipeline

A local, repeatable ingestion pipeline that turns spreadsheet batches into a
quality-controlled SQLite analytical table, with a full data-exception and
lineage ledger and an Excel reconciliation handoff.

> **Portfolio disclosure:** this is a self-initiated portfolio concept and a
> planned, self-run demonstration — not a client engagement. All numbers shown
> here were produced by running the pipeline in this repository on the
> datasets described in [DATA_CARD.md](DATA_CARD.md).
> Builder: **fotroslab** — https://github.com/fotroslab

## What it does

```
spreadsheet (.xlsx/.csv)
        │
        ▼
 intake ──► SHA-256 fingerprint + schema check (column names/types)
        │
        ▼
 validate ─► clean & parse each row; reason codes; quality flags
        │
        ▼
 staging ──► in-memory disposition: ACCEPTED_NEW | CORRECTED |
        │            DUPLICATE_SKIPPED | REJECTED | CONFLICTED
        ▼
 commit ───► single SQLite transaction (all-or-nothing rollback)
        │
        ▼
 export ───► read-only Excel reconciliation workbook (handoff)
```

- **Idempotent replay** — re-ingesting the same file (or the same rows in a
  different file/column order) adds no new logical records. The file hash is a
  lineage fingerprint, never the deduplication key; the logical key is
  `business_key + stock_code + event_date + customer_id`.
- **Counting contract** — every source row receives exactly one disposition, so
  `source_rows = accepted_new + corrected + duplicate_skipped + rejected + conflicted`
  is enforced per batch (`v_batch_summary.counts_match`).
- **Amount control** — per batch and currency, the parseable source amount must
  equal the disposition partition (`control_totals.reconciles`); amounts in
  non-allowed currencies are bucketed under `UNKNOWN`, never silently dropped
  or converted.
- **Transactional commit** — a crash mid-batch rolls back completely; the batch
  ledger records the attempt and a retry re-runs cleanly.
- **Human review for conflicts** — same logical key with an incompatible
  payload and no allowed revision goes to `conflicted_records`
  (`PENDING_REVIEW`), never silently overwritten.

## Verified demonstration (real data)

UCI Online Retail (CC BY 4.0), first 2,000 rows, then two replay batches.
All figures are outputs of actual runs recorded in `data/demo_real.db` and
`handoff/batch_reconciliation.xlsx`:

| Batch | File (origin REAL) | Source rows | Accepted new | Duplicate skipped | Conflicted | Rejected | Counts match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B-20261127-001 | real_subset_2000.csv | 2,000 | 1,917 | 34 | 49 | 0 | ✅ |
| B-20261127-002 | batch_002_overlap.csv (replay slice) | 1,600 | **0** | 1,552 | 48 | 0 | ✅ |
| B-20261127-003 | batch_003_reordered.csv (columns reversed) | 2,000 | **0** | 1,951 | 49 | 0 | ✅ |

- Amount control: batch 001 source £37,814.17 = accepted £37,381.61 + duplicates
  £144.75 + conflicts £287.81 (`reconciles = 1` for every batch).
- Final accepted state: **1,917 logical rows, £37,381.61** — the replay batches
  added zero rows and zero amount.
- Lineage coverage: one disposition row per source row for every batch.
- Data quality flags on accepted rows (per-batch events): `CUSTOMER_MISSING`
  (533 rows in the first load), `ZERO_PRICE` (6 rows).
- Conflict queue: 42 distinct logical keys — matching exactly the 42 conflict
  groups found independently in the source profile.

Paths not exercisable on the single-currency, revision-less real dataset
(correction, unknown currency, schema drift, multi-error counting) are proven
on the owner-approved labeled synthetic fixtures in a separate database and
workbook: `data/demo_synthetic.db`, `handoff/synthetic_demo_reconciliation.xlsx`.

## Test suite

`pytest` — **13 passed** (see `tests/test_pipeline.py`): replay idempotency,
cross-file duplicate with reordered columns, empty batch, schema drift,
crash-before-commit + rollback + retry, mixed-batch counting contract, amount
control reconciliation, revision correction with audit trail, conflict queue,
unknown-currency rejection, multi-error single rejection, no-silent-null-to-zero,
and real-subset quality findings.

## Repository layout

```
PROJECT_WALKTHROUGH.pdf        zero-to-100 walkthrough: problem, solution, results
configs/pipeline_config.json   data contract (key, payload, currency allowlist)
sql/schema.sql                 SQLite schema: batches, accepted_records,
                               record_history, rejected_records,
                               conflicted_records, lineage, quality_flags,
                               control_totals + reconciliation views
sql/control_queries.sql        control/verification queries
src/db.py                      connection + schema init
src/validation.py              row validation, reason codes, quality flags
src/ingest.py                  batch ingestion CLI (transactional)
src/export.py                  read-only reconciliation workbook export
scripts/prepare_demo_batches.py  builds the derived replay batches
scripts/run_control_queries.py   prints control-query result sets
tests/                         pytest suite + fixtures (see fixtures/FIXTURES_README.md)
data/                          raw source, derived batches, demo databases
handoff/                       reconciliation workbooks + overview PDF
docs/                          self-contained public website (GitHub Pages /docs)
```

## Run it

```bash
pip install -r requirements.txt
pytest tests/ -q

# demo: ingest the real subset, then the two replay batches
python -m src.ingest --db data/demo_real.db --file tests/fixtures/real_subset_2000.csv --origin REAL
python -m src.ingest --db data/demo_real.db --file data/batches/batch_002_overlap.csv --origin REAL
python -m src.ingest --db data/demo_real.db --file data/batches/batch_003_reordered.csv --origin REAL

# labeled synthetic fixtures (separate store)
python tests/make_fixtures.py
for f in correction conflict unknown_currency schema_drift empty multi_error mixed; do
  python -m src.ingest --db data/demo_synthetic.db --file tests/fixtures/synthetic_$f.csv --origin SYNTHETIC_FIXTURE
done

# reconciliation handoff + control queries
python -m src.export --db data/demo_real.db --out handoff/batch_reconciliation.xlsx
python scripts/run_control_queries.py --db data/demo_real.db
```

Details and owner checklist: [RUNBOOK.md](RUNBOOK.md), [HANDOFF.md](HANDOFF.md).
Dataset provenance and licensing: [DATA_CARD.md](DATA_CARD.md).
Honest scope and untested areas: [LIMITATIONS.md](LIMITATIONS.md).

## Data licensing and attribution

Real data: UCI Online Retail, Chen, Sain et al., CC BY 4.0 — attribution
required and provided in DATA_CARD.md. Synthetic fixtures are original test
inputs created for this project. No fabricated client data, metrics, or
engagement history is presented anywhere in this project.

## Power BI (optional extension)

Deliberately out of MVP scope. The output contract a BI layer would consume is
already defined and stable: the accepted table plus the reconciliation views
(`v_batch_summary`, `v_reconciliation`, `v_disposition_totals`,
`v_quality_flag_totals`) and the exception tables. No `.pbix` is included; its
absence is not a defect of this deliverable.
