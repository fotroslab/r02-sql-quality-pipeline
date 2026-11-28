"""Build the before/after data-quality chart used in the walkthrough PDFs.

Output: handoff/before_after_quality.png (public-safe, English labels)
Regenerate with: python scripts/make_before_after_chart.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "handoff" / "before_after_quality.png"

ACCENT = "#1F4E79"
OK = "#2E7D51"
WARN = "#C77B00"
BAD = "#A63A3A"
INK = "#222222"
GREY = "#555555"


def main() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 3.8), dpi=160)
    fig.patch.set_facecolor("white")

    # ---- BEFORE: issues found in the raw 2,000-row real batch ----
    ax = axes[0]
    labels = ["Missing\nCustomerID", "Exact duplicate\nrows", "Conflict\nkeys", "Zero-price\nrows"]
    vals = [533, 70, 42, 6]
    colors = [BAD, WARN, WARN, GREY]
    bars = ax.barh(labels[::-1], vals[::-1], color=colors[::-1], height=0.62)
    ax.set_title("BEFORE — raw batch of 2,000 real rows", fontsize=11, color=ACCENT, fontweight="bold", pad=10)
    ax.set_xlabel("rows with the issue", fontsize=9, color=INK)
    ax.tick_params(colors=INK, labelsize=9)
    for b in bars:
        ax.text(b.get_width() + 8, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,}",
                va="center", fontsize=9, color=INK)
    ax.set_xlim(0, 620)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GREY)

    # ---- AFTER: pipeline dispositions of the same batch ----
    ax = axes[1]
    labels = ["Accepted\n(unique rows)", "Duplicates\nskipped", "Conflicts\nqueued for review", "Rejected\n(all had reasons)"]
    vals = [1917, 34, 49, 0]
    colors = [OK, ACCENT, WARN, BAD]
    bars = ax.barh(labels[::-1], vals[::-1], color=colors[::-1], height=0.62)
    ax.set_title("AFTER — the same batch through the pipeline", fontsize=11, color=ACCENT, fontweight="bold", pad=10)
    ax.set_xlabel("rows per disposition", fontsize=9, color=INK)
    ax.tick_params(colors=INK, labelsize=9)
    for b in bars:
        ax.text(b.get_width() + 26, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,}",
                va="center", fontsize=9, color=INK)
    ax.set_xlim(0, 2350)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GREY)

    fig.suptitle("Real data: UCI Online Retail subset — every row keeps exactly one disposition (parts sum to the whole)",
                 fontsize=9.5, color=GREY, y=0.02, x=0.5)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(OUT, bbox_inches="tight", facecolor="white")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
