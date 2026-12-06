"""Optional plot regeneration: python scripts/plot_timings.py"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parents[1] / "results/harness"
with (folder/"timings.csv").open(encoding="utf8") as stream:
    rows = list(csv.DictReader(stream))
fig, axes = plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
for ax, operations, xlabel in zip(axes,[("search","read"),("episode","replay")],
                                  ["Documents in corpus","Steps in episode"]):
    for operation in operations:
        subset = [r for r in rows if r["operation"] == operation]
        ax.plot([int(r["size"]) for r in subset],[float(r["median_us"]) for r in subset],
                marker="o",label=operation.capitalize())
    ax.set(xscale="log",yscale="log",xlabel=xlabel,ylabel="Median elapsed time (µs)")
    ax.legend()
    ax.grid(alpha=.2)
fig.suptitle("Local harness timing · 21 repetitions per point")
fig.savefig(folder/"timings.png",dpi=160)
