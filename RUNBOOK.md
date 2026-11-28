# RUNBOOK — R02 Spreadsheet-to-SQL Batch Quality Pipeline

Everything below was executed and verified on 2026-11-27 (Python 3.13,
pandas 2.2.3, openpyxl 3.1.5, pytest 9.0.3). Commands are run from the
project root `r02-sql-quality-pipeline/`.

## 0. Prerequisites

- Python 3.11+ with pip
- No database server, no network access needed after the dataset is in place

## 1. Install

```bash
python -m venv .venv && source .venv/bin/activate   # optional
pip install -r requirements.txt
```

## 2. Run the test suite

```bash
pytest tests/ -q
```

Expected: `13 passed`. The suite builds throwaway databases in a temp
directory; it never touches `data/demo_real.db`.

## 3. Regenerate fixtures (optional; deterministic)

```bash
python tests/make_fixtures.py              # labeled synthetic fixtures
python scripts/prepare_demo_batches.py     # derived real replay batches
```

## 4. Ingest real data (demo sequence)

```bash
python -m src.ingest --db data/demo_real.db --file tests/fixtures/real_subset_2000.csv --origin REAL
python -m src.ingest --db data/demo_real.db --file data/batches/batch_002_overlap.csv --origin REAL
python -m src.ingest --db data/demo_real.db --file data/batches/batch_003_reordered.csv --origin REAL
```

Expected result (batch ids use today's date):

| Batch | source_rows | accepted_new | duplicate_skipped | conflicted | rejected |
| --- | --- | --- | --- | --- | --- |
| 001 | 2,000 | 1,917 | 34 | 49 | 0 |
| 002 | 1,600 | **0** | 1,552 | 48 | 0 |
| 003 | 2,000 | **0** | 1,951 | 49 | 0 |

`accepted_new = 0` on 002/003 is the **pass condition**: the replay batches
must not add rows. Re-running any of the three commands a second time must
also print `accepted_new: 0` (idempotent replay).

To reset the demo: `rm data/demo_real.db` and re-run the three commands.

## 5. Ingest the labeled synthetic fixtures (separate store)

```bash
python tests/make_fixtures.py
for f in correction conflict unknown_currency multi_error mixed; do
  python -m src.ingest --db data/demo_synthetic.db --file tests/fixtures/synthetic_$f.csv --origin SYNTHETIC_FIXTURE
done
```

(`schema_drift` and `empty` are also ingested by the pytest suite; ingesting
them here prints `FAILED_SCHEMA` / `EMPTY` and exits non-zero — that is the
expected behavior, not an error.)

## 6. Export the reconciliation workbooks

```bash
python -m src.export --db data/demo_real.db --out handoff/batch_reconciliation.xlsx
python -m src.export --db data/demo_synthetic.db --out handoff/synthetic_demo_reconciliation.xlsx
```

Open in Excel/LibreOffice and check (see HANDOFF.md §7): `batch_summary`
`counts_match = 1` on every row; `control_totals` `reconciles = 1` on every
row; `conflicts_sample` populated for the real store.

## 7. Control queries

```bash
python scripts/run_control_queries.py --db data/demo_real.db
# or: sqlite3 data/demo_real.db < sql/control_queries.sql
```

Pass conditions: query 1 `ok = 1` on all rows; query 2 `ok = 1` on all rows;
query 3 lineage rows equal source rows on all batches; query 4
`duplicate_logical_keys = 0`.

## 8. Demonstrate rollback (crash before commit)

```bash
python - <<'PY'
from src.ingest import ingest_file, load_config
r = ingest_file("data/demo_real.db", "tests/fixtures/real_subset_2000.csv",
                origin="REAL", config=load_config(), simulate_crash=True)
print(r["status"])   # ROLLED_BACK
PY
python scripts/run_control_queries.py --db data/demo_real.db
```

Expected: the failed attempt is recorded in `batches` with status
`ROLLED_BACK`; accepted rows, lineage and control totals are unchanged
(1,917 / £37,381.61). A normal retry afterwards commits cleanly (and, being a
replay, still adds 0 rows).

## 9. Inspect the store

```bash
sqlite3 data/demo_real.db
```

Useful views: `v_batch_summary`, `v_reconciliation`, `v_disposition_totals`,
`v_quality_flag_totals`. Quick view queries are listed in HANDOFF.md §2.
