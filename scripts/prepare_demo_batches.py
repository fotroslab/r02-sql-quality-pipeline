"""Prepare the derived demo batch files from the real UCI source file.

Both files replay rows that batch_001 (the first 2,000 source rows) has
already loaded, so a correct run must report accepted_new = 0 for both:

batch_002_overlap.csv:   source rows 400..1999 re-exported unchanged
                         (1,600 rows) -> duplicate_skipped / conflicted only.
batch_003_reordered.csv: source rows 0..1999 re-exported with the columns
                         reordered (2,000 rows) -> a column-order change must
                         not double the data.

Both files are documented transformations of real data (see DATA_CARD.md),
not synthetic data. Regenerate with: python scripts/prepare_demo_batches.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "online_retail.xlsx"
OUT = ROOT / "data" / "batches"


def main() -> None:
    df = pd.read_excel(RAW)
    OUT.mkdir(parents=True, exist_ok=True)
    overlap = df.iloc[400:2000]
    overlap.to_csv(OUT / "batch_002_overlap.csv", index=False)
    reordered = df.iloc[0:2000][list(reversed(df.columns))]
    reordered.to_csv(OUT / "batch_003_reordered.csv", index=False)
    print("wrote", OUT / "batch_002_overlap.csv", overlap.shape)
    print("wrote", OUT / "batch_003_reordered.csv", reordered.shape)


if __name__ == "__main__":
    main()
