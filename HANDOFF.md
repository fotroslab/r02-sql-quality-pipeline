# HANDOFF — R02 Spreadsheet-to-SQL Batch Quality Pipeline

Prepared 2026-11-27 by **fotroslab** (https://github.com/fotroslab).
This project is a self-initiated portfolio concept and planned demo — not a
client engagement. Companion docs: README.md, DATA_CARD.md, LIMITATIONS.md,
RUNBOOK.md, and PROJECT_WALKTHROUGH.pdf (the zero-to-100 project story).

## 1. File map

```
r02-sql-quality-pipeline/
├── README.md                        project overview + verified demo results
├── DATA_CARD.md                     dataset provenance, license, profile, contract
├── LIMITATIONS.md                   verified vs not-verified, scope notes
├── RUNBOOK.md                       exact commands + pass conditions
├── HANDOFF.md                       this document
├── PROJECT_WALKTHROUGH.pdf          zero-to-100 walkthrough: problem, solution, results
├── requirements.txt                 pandas, openpyxl, reportlab, pytest
├── configs/
│   └── pipeline_config.json         data contract (GBP allowlist, logical key, payload)
├── sql/
│   ├── schema.sql                   tables, indexes, views (idempotent init)
│   └── control_queries.sql          10 control/verification queries
├── src/
│   ├── __init__.py
│   ├── db.py                        SQLite connect + schema init
│   ├── validation.py                row validation, reason codes, quality flags
│   ├── ingest.py                    batch CLI: hash → validate → stage → commit/rollback
│   └── export.py                    read-only reconciliation workbook
├── scripts/
│   ├── prepare_demo_batches.py      builds derived REAL replay batches
│   ├── run_control_queries.py       prints control-query result sets
│   └── make_overview_pdf.py         regenerates the one-page overview PDF
├── tests/
│   ├── conftest.py
│   ├── test_pipeline.py             13 acceptance tests (all passing)
│   ├── make_fixtures.py             deterministic synthetic fixture generator
│   └── fixtures/
│       ├── FIXTURES_README.md       fixture labeling rules
│       ├── real_subset_2000.csv     REAL: first 2,000 UCI rows
│       └── synthetic_*.csv          SYNTHETIC_FIXTURE (7 files, labeled)
├── data/
│   ├── raw/online_retail.xlsx       REAL source (UCI, CC BY 4.0, 23.7 MB)
│   ├── batches/                     derived REAL replay batches
│   ├── demo_real.db                 demo store — real data only
│   └── demo_synthetic.db            demo store — labeled fixtures only
└── handoff/
    ├── batch_reconciliation.xlsx    main deliverable workbook (REAL)
    ├── synthetic_demo_reconciliation.xlsx  fixture-path workbook (labeled)
    └── r02_pipeline_overview.pdf    one-page overview (client preview)

docs/                                 PUBLIC WEBSITE (GitHub Pages, /docs)
├── index.html                        self-contained single-page site (no external assets)
└── assets/                           downloadable deliverables linked from the site
    ├── batch_reconciliation.xlsx
    ├── synthetic_demo_reconciliation.xlsx
    └── r02_pipeline_overview.pdf
```

## 2. Quick view of the store

```sql
sqlite3 data/demo_real.db
```

```sql
-- batch ledger + counting contract
SELECT batch_id, source_file, source_rows, accepted_new, duplicate_skipped,
       conflicted, rejected, counts_match FROM v_batch_summary;

-- amount control per batch/currency
SELECT * FROM v_reconciliation;

-- accepted analytical table
SELECT business_key, stock_code, event_date, customer_id, quantity,
       unit_price, signed_amount, quality_flags
FROM accepted_records LIMIT 20;

-- exception ledgers
SELECT reason_codes, COUNT(*) FROM rejected_records GROUP BY 1;
SELECT logical_key, reason, status FROM conflicted_records
WHERE status = 'PENDING_REVIEW' GROUP BY logical_key LIMIT 20;

-- lineage for one batch
SELECT disposition, COUNT(*) FROM lineage
WHERE batch_id = (SELECT MIN(batch_id) FROM batches) GROUP BY 1;
```

## 3. Exact run steps (owner-executed)

1. Copy the whole `r02-sql-quality-pipeline/` folder to your machine.
2. `pip install -r requirements.txt`
3. `pytest tests/ -q` → expect `13 passed`.
4. Follow RUNBOOK §4–§6 to rebuild the demo stores and workbooks (≈ 1 minute),
   or use the shipped `data/demo_real.db` + `handoff/batch_reconciliation.xlsx`
   as-is.
5. Open the workbooks in Excel and check §7 below.

## 4. Expected behavior (pass conditions)

- Re-ingesting any already-loaded file prints `accepted_new: 0` — never more.
- Batches 002/003 (replay files) must show `accepted_new = 0`.
- `counts_match = 1` and `reconciles = 1` on every row of the workbook.
- A file with a missing required column fails with `FAILED_SCHEMA` and loads
  nothing. An empty file reports `EMPTY`. A corrupted/unreadable file reports
  `UNREADABLE_FILE`. All three are recorded in `batches` and exit non-zero.
- A simulated crash prints `ROLLED_BACK`, leaves the store unchanged, and a
  retry commits cleanly (RUNBOOK §8).
- Same logical key + higher `revision` → correction with full audit history.
  Same key + same revision + different payload → conflict row, store unchanged.
- Null/unparseable required values are rejected with reason codes — never
  coerced to zero.

## 5. Upload destinations

| Artifact | Destination | Notes |
| --- | --- | --- |
| Whole repo (code, docs, tests) | GitHub — github.com/fotroslab as a public portfolio repo | Add repo-level LICENSE note (code MIT optional); keep dataset out of git (see below) |
| `data/raw/online_retail.xlsx` | **Not committed** — keep local or download per DATA_CARD.md | 23.7 MB source file; UCI CC BY 4.0 attribution lives in DATA_CARD.md; add `data/raw/` to `.gitignore` |
| `handoff/batch_reconciliation.xlsx` | Attach to the portfolio case study / freelance work-sample submission | Real-data workbook; label as UCI Online Retail demo |
| `handoff/synthetic_demo_reconciliation.xlsx` | Only alongside an explicit "labeled synthetic test fixtures" caption | Never present as real-data results |
| `handoff/r02_pipeline_overview.pdf` | Client-preview attachment / portfolio page | States the self-initiated portfolio disclosure itself |
| `docs/` (site) | Published by GitHub Pages: Settings → Pages → Deploy from a branch → `main` + `/docs` → Save | Public-safe only: no internal owner material, no raw dataset; live URL `https://fotroslab.github.io/r02-sql-quality-pipeline/` |

Permissions to keep: builder identity fotroslab only; no invented client
names, rates, or engagement claims; UCI CC BY 4.0 attribution retained
wherever the dataset or derived files are shown.

## 6. Verification checklist (evidence recorded 2026-11-27)

- [x] `pytest tests/ -q` → 13 passed
- [x] B-20261127-001: 2,000 rows → 1,917 accepted / 34 dup / 49 conflicted / 0 rejected, `counts_match = 1`
- [x] B-20261127-002: 1,600 rows → 0 accepted (1,552 dup / 48 conflicted)
- [x] B-20261127-003: 2,000 rows → 0 accepted (1,951 dup / 49 conflicted)
- [x] Amount control: £37,814.17 = £37,381.61 + £144.75 + £287.81, `reconciles = 1`
- [x] Lineage coverage = source rows for every batch; `duplicate_logical_keys = 0`
- [x] Conflict queue: 42 distinct keys (matches independent source profiling)
- [x] Synthetic store: correction / conflict / unknown-currency / multi-error / mixed paths behaved per contract (5 batches)
- [ ] Owner-side: open both workbooks in Excel once (rendering was verified programmatically only — see LIMITATIONS.md)

## 7. Pending items

- Owner visual check of the workbooks in Excel/LibreOffice (the one environment
  check this build could not perform).
- Enable the public site: in the repository go to **Settings → Pages**, under
  **Build and deployment** choose **Deploy from a branch**, select branch
  `main` and folder `/docs`, click **Save**, then use **Visit site** and test
  the page buttons. The site can be public even if the repository is private;
  `docs/` contains only public-safe content (verified 2026-11-27).
- Optional: Power BI/.pbix on top of the defined views — explicitly out of MVP
  scope; absence is not a defect.
- Optional: ingest the full 541,909-row source if a larger demo is wanted
  (commands identical; profiling already done).
