"""Figures and derived numbers for revision 1, from experiments/results/revision1/*.csv."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results" / "revision1"
FIG = ROOT / "Supercomputing_May_13th_2026" / "manuscript" / "Figures"
LABELS = {"erp_pm": "ERP-ProcessMiner", "pm4py_object": "pm4py (EventLog object)",
          "pm4py_frame": "pm4py (DataFrame)"}
COLORS = {"erp_pm": "#2a78d6", "pm4py_object": "#eb6834", "pm4py_frame": "#1baf7a"}


def slopes():
    raw = pd.read_csv(RES / "timing_raw.csv")
    out = {}
    for tool, g in raw.groupby("tool"):
        means = g.groupby("events")["total_s"].mean()
        x, y = np.log10(means.index.values), np.log10(means.values)
        (b, a), cov = np.polyfit(x, y, 1, cov=True)
        r2 = 1 - ((y - (a + b * x)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        out[tool] = dict(slope=float(b), se=float(np.sqrt(cov[0, 0])), r2=float(r2))
    (RES / "timing_slopes.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def loglog_figure(fit):
    raw = pd.read_csv(RES / "timing_raw.csv")
    fig, ax = plt.subplots(figsize=(5.2, 3.6), dpi=300)
    for tool in LABELS:
        g = raw[raw.tool == tool].groupby("events")["total_s"]
        m, sd = g.mean(), g.std(ddof=1)
        ax.errorbar(m.index, m.values, yerr=sd.values, marker="o", ms=4, lw=1.6, capsize=2,
                    color=COLORS[tool], label=f"{LABELS[tool]} (slope {fit[tool]['slope']:.3f})")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Events"); ax.set_ylabel("Time: event log + DFG (s)")
    ax.grid(True, which="major", color="#e4e3df", lw=0.6)
    ax.legend(frameon=False, fontsize=7.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_rq3_loglog.png")
    plt.close(fig)


if __name__ == "__main__":
    fit = slopes()
    print(json.dumps(fit, indent=2))
    loglog_figure(fit)
