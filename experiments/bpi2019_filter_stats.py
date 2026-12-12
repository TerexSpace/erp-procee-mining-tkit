"""
BPI Challenge 2019: what the activity filter keeps (filtering funnel).

    python experiments/bpi2019_filter_stats.py path/to/BPI_Challenge_2019.xes

Source: BPI Challenge 2019, 4TU.ResearchData,
https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1
(unzip the download first; the script reads the .xes file).

Reads the full log, applies the same steps as the experiments (timestamps
made timezone-naive, keep the three activities used in the paper, split into
one table per activity) and reports events, cases and activity types after
each step. It checks the result against the committed tables in
experiments/data/bpi2019_*.csv, records the SHA-256 of the XES file, and writes

    experiments/results/revision1/bpi_filter_stats.json
    experiments/results/revision1/bpi_filter_funnel.tex   (LaTeX table rows)
"""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pm4py

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "experiments" / "data"
OUT = ROOT / "experiments" / "results" / "revision1"
KEPT = {"Create Purchase Order Item": "po_creation",
        "Record Goods Receipt": "goods_receipt",
        "Record Invoice Receipt": "invoice_receipt"}


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def summary(df):
    return {"events": int(len(df)), "cases": int(df["case_id"].nunique()),
            "activity_types": int(df["activity"].nunique())}


def main(xes_path):
    xes_path = Path(xes_path)
    raw = pm4py.convert_to_dataframe(pm4py.read_xes(str(xes_path)))
    df = raw.rename(columns={"case:concept:name": "case_id", "concept:name": "activity",
                             "time:timestamp": "timestamp"})
    df["case_id"] = df["case_id"].astype(str)
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.tz_localize(None)

    funnel = [("Full log", summary(df))]
    no_ts = df["timestamp"].isna()
    if no_ts.any():
        df = df[~no_ts]
        funnel.append(("Events with a timestamp", summary(df)))
    kept = df[df["activity"].isin(KEPT)]
    funnel.append(("Three activities kept", summary(kept)))

    # Agreement with the committed tables used by the experiments.
    agreement = {}
    for activity, name in KEPT.items():
        committed = pd.read_csv(DATA / f"bpi2019_{name}.csv", dtype={"case_id": str})
        mine = kept[kept["activity"] == activity]
        agreement[name] = {
            "rows_from_xes": int(len(mine)), "rows_committed": int(len(committed)),
            "same_cases": set(mine["case_id"]) == set(committed["case_id"]),
        }

    acts_per_case = kept.groupby("case_id")["activity"].nunique()
    stats = {
        "source_file": xes_path.name,
        "source_sha256": sha256(xes_path),
        "funnel": [{"step": step, **s} for step, s in funnel],
        "before_filter": funnel[0][1],
        "after_filter": funnel[-1][1],
        "events_per_kept_activity": {a: int(n) for a, n in kept["activity"].value_counts().items()},
        "removed_activity_types": int(df["activity"].nunique() - kept["activity"].nunique()),
        "removed_events": int(funnel[0][1]["events"] - len(kept)),
        "cases_without_any_kept_activity": int(funnel[0][1]["cases"] - kept["case_id"].nunique()),
        "cases_with_all_three_kept_activities": int((acts_per_case == 3).sum()),
        "ten_most_frequent_removed_activities": {
            a: int(n) for a, n in df.loc[~df["activity"].isin(KEPT), "activity"].value_counts().head(10).items()
        },
        "agreement_with_committed_tables": agreement,
        "matches_committed_tables": all(v["rows_from_xes"] == v["rows_committed"] and v["same_cases"]
                                        for v in agreement.values()),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bpi_filter_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
    rows = [f"{step} & {s['events']:,} & {s['cases']:,} & {s['activity_types']} \\\\"
            for step, s in funnel]
    (OUT / "bpi_filter_funnel.tex").write_text("\n".join(rows).replace(",", "{,}") + "\n")
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    if not stats["matches_committed_tables"]:
        print("\nWARNING: the filtered log does not match experiments/data/bpi2019_*.csv", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
