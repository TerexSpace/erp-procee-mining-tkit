"""
BPI Challenge 2019: what the activity filter keeps (reviewer 2, point 2).

    python experiments/bpi2019_filter_stats.py [path/to/BPI_Challenge_2019.xes]

Reads the full log and reports events, cases and activity types before and
after keeping only the three activities used in the paper (the same filter
as experiments/bpi2019_realworld.py). Writes
experiments/results/revision1/bpi_filter_stats.json and prints a summary.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import pm4py

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_XES = ROOT / "experiments" / "data" / "BPI_Challenge_2019.xes"
OUT = ROOT / "experiments" / "results" / "revision1" / "bpi_filter_stats.json"
KEPT = ["Create Purchase Order Item", "Record Goods Receipt", "Record Invoice Receipt"]


def summary(df):
    return {
        "events": int(len(df)),
        "cases": int(df["case:concept:name"].nunique()),
        "activity_types": int(df["concept:name"].nunique()),
    }


def main(xes_path):
    df = pm4py.convert_to_dataframe(pm4py.read_xes(str(xes_path)))
    kept = df[df["concept:name"].isin(KEPT)]
    acts_per_case = kept.groupby("case:concept:name")["concept:name"].nunique()
    stats = {
        "source": str(Path(xes_path).name),
        "before_filter": summary(df),
        "after_filter": summary(kept),
        "kept_activities": KEPT,
        "events_per_kept_activity": {a: int(n) for a, n in kept["concept:name"].value_counts().items()},
        "removed_activity_types": int(df["concept:name"].nunique() - kept["concept:name"].nunique()),
        "removed_events": int(len(df) - len(kept)),
        "cases_without_any_kept_activity": int(df["case:concept:name"].nunique() - kept["case:concept:name"].nunique()),
        "cases_with_all_three_kept_activities": int((acts_per_case == 3).sum()),
        "ten_most_frequent_removed_activities": {
            a: int(n) for a, n in df.loc[~df["concept:name"].isin(KEPT), "concept:name"].value_counts().head(10).items()
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_XES)
