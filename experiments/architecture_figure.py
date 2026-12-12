"""Draw the pipeline figure of the manuscript (Figures/architecture_diagram.png)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "Supercomputing_May_13th_2026" / "manuscript" / "Figures" / "architecture_diagram.png"
INK, MUTED = "#0b0b0b", "#52514e"
FILL = {"input": "#dbe8f8", "config": "#d8f0e5", "stage": "#ece9f8", "output": "#fbe3d9"}
EDGE = {"input": "#2a78d6", "config": "#1baf7a", "stage": "#6250d6", "output": "#eb6834"}


def box(ax, x, y, w, h, kind, title, sub=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=FILL[kind], ec=EDGE[kind], lw=1.4))
    ax.text(x + w / 2, y + h / 2 + (0.13 if sub else 0), title, ha="center", va="center",
            fontsize=8.6, color=INK, fontweight="bold")
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.2, sub, ha="center", va="center", fontsize=8, color=MUTED)


def arrow(ax, x0, y0, x1, y1):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.1, shrinkA=2, shrinkB=2))


fig, ax = plt.subplots(figsize=(9.6, 4.6), dpi=300)
ax.set_xlim(0, 12); ax.set_ylim(0, 6); ax.axis("off")

# inputs
for i, (name, sub) in enumerate([("PO table", "case key PO_NUMBER"), ("Goods receipts", "case key PO_NUMBER"),
                                 ("Invoices", "reference GR_REF")]):
    box(ax, 0.2 + i * 2.05, 4.75, 1.85, 0.95, "input", name, sub)
box(ax, 6.55, 4.75, 2.6, 0.95, "config", "Declarative configuration", "tables, case key, links, rules")

# stages
stages = [("1  Load and validate", "O(R)"), ("2  Link to cases", "O(R) expected"),
          ("3  Extract columns", "O(R)"), ("4  Sort, build traces", "one sort: O(n log n)"),
          ("5  DFG", "O(n + |E|)"), ("6  Heuristics Miner", "O(|A| + |E|)")]
w, h, y = 1.78, 1.0, 2.55
xs = [0.2 + i * 1.97 for i in range(6)]
for x, (t, sub) in zip(xs, stages):
    box(ax, x, y, w, h, "stage", t, sub)
for x0, x1 in zip(xs[:-1], xs[1:]):
    arrow(ax, x0 + w, y + h / 2, x1, y + h / 2)
for i in range(3):
    arrow(ax, 0.2 + i * 2.05 + 0.92, 4.75, xs[0] + w / 2, y + h)
arrow(ax, 7.85, 4.75, xs[1] + w / 2, y + h)

# outputs
outs = [(xs[3], "Event log", "Event, Trace, EventLog"), (xs[4], "DFG", "edge counts, durations"),
        (xs[5], "Petri net", "replay; pm4py adapter")]
for x, t, sub in outs:
    box(ax, x, 0.35, w, 0.95, "output", t, sub)
    arrow(ax, x + w / 2, y, x + w / 2, 1.3)
ax.text(xs[1] + w / 2, 1.85, "missing / multiple matches:\ndrop, keep, error / error, drop, first, all",
        ha="center", va="center", fontsize=7.4, color=MUTED)
ax.text(11.9, 0.05, "R: input rows   n: events   A: activities   E: DFG edges", ha="right", va="bottom",
        fontsize=7.4, color=MUTED)
fig.tight_layout()
fig.savefig(OUT)
print(OUT)
