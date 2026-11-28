# Test fixtures

## Real data

- `real_subset_2000.csv` — the first 2,000 rows of the UCI Online Retail
  dataset (CC BY 4.0, DOI 10.24432/C5BW33), exported unchanged from
  `data/raw/online_retail.xlsx`. Origin label: REAL. See DATA_CARD.md.

## Synthetic fixtures (owner-approved scope)

All files prefixed `synthetic_` are small, hand-authored, deterministic
test inputs created with explicit owner approval. They exist only to
exercise pipeline paths the real dataset cannot cover (revision
corrections, unknown currency, schema drift, empty batch, multi-error
rows). They are not a dataset, carry no findings about real data, and
are ingested with origin label SYNTHETIC_FIXTURE so they can never be
confused with real-data results.

Regenerate with: `python tests/make_fixtures.py`
