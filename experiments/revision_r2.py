"""
Additional experiments for the revised manuscript (second round of changes).

    python experiments/revision_r2.py all
    python experiments/revision_r2.py timing_seeds   # 5 datasets per size, bootstrap CIs, local slopes
    python experiments/revision_r2.py gc             # garbage-collector share of the super-linear growth
    python experiments/revision_r2.py memory_large   # peak memory at 2M and 4M events
    python experiments/revision_r2.py linking        # linking: correctness against ground truth, scaling
    python experiments/revision_r2.py streaming      # StreamingDFG vs pm4py streaming DFG
    python experiments/revision_r2.py parallel       # case-partitioned multi-process DFG

Outputs go to experiments/results/revision1/ next to those of revision_r1.py;
each experiment writes <experiment>_environment.json.
"""

import gc
import json
import random
import sys
import time
import tracemalloc
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revision_r1 as r1  # noqa: E402  (also puts src/ on sys.path)

from erp_processminer.discovery.directly_follows import discover_dfg  # noqa: E402
from erp_processminer.discovery.parallel import discover_dfg_partitioned  # noqa: E402
from erp_processminer.discovery.streaming import StreamingDFG  # noqa: E402
from erp_processminer.io_erp.linking import resolve_case_ids  # noqa: E402
from erp_processminer.io_erp.mappings import apply_mapping_vectorized  # noqa: E402

OUT = r1.OUT
TOOLS = r1.TOOLS
SEEDS = (42, 1, 2, 3, 4)
SIZES = r1.SIZES + [250_000]
BOOT = 10_000


def _boot_ci(values, stat=np.mean, n=BOOT, seed=0):
    """Percentile bootstrap 95% interval of *stat* over the given values."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(values), size=(n, len(values)))
    stats = stat(values[idx], axis=1)
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


# --------------------------------------------------------------- timing, seeds

def exp_timing_seeds(sizes=SIZES, seeds=SEEDS, n_timed=5):
    """Dataset (generator seed) is the experimental unit; runs are averaged within it."""
    raw, equal = [], []
    for seed in seeds:
        for size in sizes:
            df = r1.p2p_log(size, seed=seed)
            order = random.Random(seed * 1_000_003 + size)
            first = {}
            for rep in range(n_timed + 1):
                tools = list(TOOLS)
                order.shuffle(tools)
                for tool in tools:
                    gc.collect()
                    (a, b), res = r1.run_tool(tool, df)
                    if rep == 0:
                        first[tool] = res
                    else:
                        raw.append(dict(seed=seed, cases=size, events=len(df), tool=tool, run=rep,
                                        log_s=a, graph_s=b, total_s=a + b))
            for tool in TOOLS[1:]:
                equal.append(dict(seed=seed, cases=size, events=len(df), tool=tool,
                                  same_edges=first[tool][0] == first["erp_pm"][0],
                                  same_starts=first[tool][1] == first["erp_pm"][1],
                                  same_ends=first[tool][2] == first["erp_pm"][2]))
            print(f"timing_seeds seed={seed} cases={size:>7,} events={len(df):>9,}", flush=True)
    raw = pd.DataFrame(raw)
    raw.to_csv(OUT / "timing_seeds_raw.csv", index=False)
    pd.DataFrame(equal).to_csv(OUT / "timing_seeds_equal_results.csv", index=False)
    summarise_timing_seeds(raw)


def summarise_timing_seeds(raw):
    # Per dataset: median of the timed runs.
    per_seed = (raw.groupby(["seed", "cases", "tool"], as_index=False)
                .agg(events=("events", "first"), total_s=("total_s", "median"),
                     log_s=("log_s", "median"), graph_s=("graph_s", "median"),
                     cv_runs=("total_s", lambda x: float(np.std(x, ddof=1) / np.mean(x)))))
    per_seed.to_csv(OUT / "timing_seeds_per_dataset.csv", index=False)
    wide = per_seed.pivot_table(index=["seed", "cases"], columns="tool", values="total_s").reset_index()
    wide["eventlog_over_erp"] = wide["pm4py_object"] / wide["erp_pm"]
    wide["erp_over_frame"] = wide["erp_pm"] / wide["pm4py_frame"]
    rows = []
    for cases, g in wide.groupby("cases"):
        ev = per_seed[(per_seed.cases == cases)]["events"]
        row = dict(cases=cases, events_mean=float(ev.mean()), events_min=int(ev.min()),
                   events_max=int(ev.max()), datasets=len(g))
        for tool in TOOLS:
            vals = g[tool].to_numpy()
            row[f"{tool}_s"] = float(np.median(vals))
            row[f"{tool}_s_min"] = float(vals.min())
            row[f"{tool}_s_max"] = float(vals.max())
            row[f"{tool}_cv_runs_max"] = float(per_seed[(per_seed.cases == cases)
                                                         & (per_seed.tool == tool)]["cv_runs"].max())
        for ratio in ("eventlog_over_erp", "erp_over_frame"):
            vals = g[ratio].to_numpy()
            lo, hi = _boot_ci(vals)
            row[ratio] = float(vals.mean())
            row[f"{ratio}_ci_lo"], row[f"{ratio}_ci_hi"] = lo, hi
            row[f"{ratio}_min"], row[f"{ratio}_max"] = float(vals.min()), float(vals.max())
        rows.append(row)
    pd.DataFrame(rows).to_csv(OUT / "timing_seeds_summary.csv", index=False)

    # Local log-log slopes between consecutive sizes, per dataset, then CI over datasets.
    slope_rows, global_fit = [], {}
    sizes = sorted(per_seed.cases.unique())
    for tool in TOOLS:
        t = per_seed[per_seed.tool == tool]
        for s0, s1 in zip(sizes, sizes[1:]):
            vals = []
            for seed, g in t.groupby("seed"):
                a = g[g.cases == s0].iloc[0]
                b = g[g.cases == s1].iloc[0]
                vals.append(np.log(b.total_s / a.total_s) / np.log(b.events / a.events))
            lo, hi = _boot_ci(vals)
            n0 = float(t[t.cases == s0].events.mean())
            n1 = float(t[t.cases == s1].events.mean())
            nlogn = np.log((n1 * np.log(n1)) / (n0 * np.log(n0))) / np.log(n1 / n0)
            slope_rows.append(dict(tool=tool, from_events=n0, to_events=n1, slope=float(np.mean(vals)),
                                   ci_lo=lo, ci_hi=hi, nlogn_slope=float(nlogn)))
        fits = []
        for seed, g in t.groupby("seed"):
            x, y = np.log10(g.events.to_numpy()), np.log10(g.total_s.to_numpy())
            fits.append(np.polyfit(x, y, 1)[0])
        lo, hi = _boot_ci(fits)
        global_fit[tool] = dict(slope=float(np.mean(fits)), ci_lo=lo, ci_hi=hi)
    pd.DataFrame(slope_rows).to_csv(OUT / "timing_seeds_local_slopes.csv", index=False)
    (OUT / "timing_seeds_global_slopes.json").write_text(json.dumps(global_fit, indent=2) + "\n")


# ------------------------------------------------------------------- gc study

def exp_gc(sizes=(50_000, 100_000, 250_000), n_timed=5, seed=42):
    """Time ERP-PM and the pm4py EventLog path with the cyclic garbage collector on and off.

    Both build one Python object per event, so the generational collector's
    passes, which traverse all tracked objects, grow with the number of live
    objects.
    """
    rows = []
    for size in sizes:
        df = r1.p2p_log(size, seed=seed)
        for rep in range(n_timed + 1):
            for tool in ("erp_pm", "pm4py_object"):
                for mode in ("gc_on", "gc_off"):
                    gc.collect()
                    if mode == "gc_off":
                        gc.disable()
                    try:
                        (a, b), _ = r1.run_tool(tool, df)
                    finally:
                        gc.enable()
                    if rep:
                        rows.append(dict(cases=size, events=len(df), tool=tool, mode=mode, run=rep,
                                         total_s=a + b))
        print(f"gc cases={size:>7,}", flush=True)
    raw = pd.DataFrame(rows)
    raw.to_csv(OUT / "gc_raw.csv", index=False)
    med = raw.groupby(["cases", "events", "tool", "mode"], as_index=False)["total_s"].median()
    out = []
    for (tool, mode), g in med.groupby(["tool", "mode"]):
        g = g.sort_values("events")
        for (_, a), (_, b) in zip(g.iterrows(), list(g.iterrows())[1:]):
            out.append(dict(tool=tool, mode=mode, from_events=a.events, to_events=b.events,
                            from_s=a.total_s, to_s=b.total_s,
                            slope=float(np.log(b.total_s / a.total_s) / np.log(b.events / a.events))))
    pd.DataFrame(out).to_csv(OUT / "gc_local_slopes.csv", index=False)
    med.to_csv(OUT / "gc_summary.csv", index=False)


# ----------------------------------------------------------------- memory, large

def exp_memory_large():
    r1.exp_memory(sizes=[250_000, 500_000], repeats=1, tag="_large")


# --------------------------------------------------------------------- linking

LINK_CONFIG = {
    "case_id": "PO_NUMBER",
    "tables": {
        "po": {"entity_id": "PO_NUMBER", "activity": "'Create PO'", "timestamp": "PO_DATE"},
        "gr": {"entity_id": "GR_NUMBER", "activity": "'Goods Receipt'", "timestamp": "GR_DATE"},
        "inv": {"entity_id": "INV_NUMBER", "activity": "'Record Invoice'", "timestamp": "INV_DATE",
                "link": {"table": "gr", "foreign_key": "GR_REF", "references": "GR_NUMBER"}},
        "pay": {"entity_id": "PAY_NUMBER", "activity": "'Pay Invoice'", "timestamp": "PAY_DATE",
                "link": {"table": "inv", "foreign_key": "INV_REF", "references": "INV_NUMBER"}},
    },
}


def p2p_tables(n_po, missing_rate, reuse_rate, seed=7):
    """Four ERP tables with known ground truth.

    Purchase orders carry the case key. Each PO has 1-3 goods receipts (GR);
    each GR is settled by one invoice that references the GR number; each
    invoice is paid by one payment that references the invoice number
    (two- and three-hop chains). Faults:

    * *missing_rate*: share of invoices whose GR reference is empty or points
      to no GR (half each) -- the link is unrecoverable.
    * *reuse_rate*: share of GRs whose number is re-used by a GR of another,
      randomly chosen PO (number ranges per company code), so an invoice
      referencing it matches two cases.

    Returns the four tables and the true case of every invoice and payment row.
    """
    rng = np.random.default_rng(seed)
    po_ids = np.array([f"PO{i:08d}" for i in range(n_po)])
    po_date = pd.Timestamp("2023-01-01") + pd.to_timedelta(rng.integers(0, 365 * 24, n_po), unit="h")
    n_gr_per = rng.integers(1, 4, n_po)
    gr_po = np.repeat(np.arange(n_po), n_gr_per)
    n_gr = len(gr_po)
    gr_ids = np.array([f"GR{i:08d}" for i in range(n_gr)], dtype=object)
    gr_date = po_date[gr_po] + pd.to_timedelta(rng.integers(1, 240, n_gr), unit="h")
    # Number re-use: a duplicate GR row (same number) in another PO.
    reuse = rng.random(n_gr) < reuse_rate
    dup_src = np.flatnonzero(reuse)
    dup_po = rng.integers(0, n_po, len(dup_src))
    dup_po = np.where(dup_po == gr_po[dup_src], (dup_po + 1) % n_po, dup_po)
    gr = pd.DataFrame({
        "GR_NUMBER": np.concatenate([gr_ids, gr_ids[dup_src]]),
        "PO_NUMBER": np.concatenate([po_ids[gr_po], po_ids[dup_po]]),
        "GR_DATE": np.concatenate([gr_date, po_date[dup_po] + pd.to_timedelta(
            rng.integers(1, 240, len(dup_src)), unit="h")]),
    })
    inv_ids = np.array([f"IV{i:08d}" for i in range(n_gr)], dtype=object)
    inv_ref = gr_ids.copy()
    missing = rng.random(n_gr) < missing_rate
    blank = missing & (rng.random(n_gr) < 0.5)
    inv_ref[missing & ~blank] = [f"GX{i:08d}" for i in np.flatnonzero(missing & ~blank)]
    inv_ref[blank] = ""
    inv = pd.DataFrame({"INV_NUMBER": inv_ids, "GR_REF": inv_ref,
                        "INV_DATE": gr_date + pd.to_timedelta(rng.integers(1, 240, n_gr), unit="h")})
    pay = pd.DataFrame({"PAY_NUMBER": [f"PY{i:08d}" for i in range(n_gr)], "INV_REF": inv_ids,
                        "PAY_DATE": inv["INV_DATE"] + pd.to_timedelta(rng.integers(1, 240, n_gr), unit="h")})
    po = pd.DataFrame({"PO_NUMBER": po_ids, "PO_DATE": po_date})
    truth = dict(inv=pd.Series(po_ids[gr_po], index=inv_ids),
                 pay=pd.Series(po_ids[gr_po], index=pay["PAY_NUMBER"].to_numpy()),
                 recoverable=pd.Series(~missing, index=inv_ids),
                 ambiguous=pd.Series(reuse, index=inv_ids))
    return [po, gr, inv, pay], truth


def _config(on_missing, on_multiple):
    cfg = json.loads(json.dumps(LINK_CONFIG))
    for t in ("inv", "pay"):
        cfg["tables"][t]["link"].update(on_missing=on_missing, on_multiple=on_multiple)
    return cfg


def _linking_scores(resolved, truth):
    out = {}
    for table, id_col in (("inv", "INV_NUMBER"), ("pay", "PAY_NUMBER")):
        df = resolved[table]
        true_case = truth[table].reindex(df[id_col]).to_numpy()
        correct = df["PO_NUMBER"].to_numpy() == true_case
        recoverable = int(truth["recoverable"].sum())
        correct_rows = df.loc[correct, id_col].nunique()
        out[f"{table}_events"] = int(len(df))
        out[f"{table}_precision"] = float(correct.mean()) if len(df) else float("nan")
        out[f"{table}_recall"] = correct_rows / recoverable
    return out


def imperative_link(tables):
    """The hand-written pandas equivalent of the 'all' policy: two chained merges."""
    po, gr, inv, pay = tables
    g = gr[["GR_NUMBER", "PO_NUMBER"]]
    inv_l = inv.merge(g, left_on="GR_REF", right_on="GR_NUMBER", how="inner")
    pay_l = pay.merge(inv_l[["INV_NUMBER", "PO_NUMBER"]], left_on="INV_REF", right_on="INV_NUMBER",
                      how="inner")
    return inv_l, pay_l


def exp_linking():
    grid = []
    tables_cache = {}
    for missing in (0.0, 0.05, 0.20):
        for reuse in (0.0, 0.05, 0.20):
            tables, truth = p2p_tables(50_000, missing, reuse)
            tables_cache[(missing, reuse)] = (tables, truth)
            for on_missing in ("drop", "keep"):
                for on_multiple in ("drop", "first", "all"):
                    report = {}
                    resolved = resolve_case_ids(dict(zip(LINK_CONFIG["tables"], tables)),
                                                _config(on_missing, on_multiple), report)
                    row = dict(po=50_000, missing_rate=missing, reuse_rate=reuse, on_missing=on_missing,
                               on_multiple=on_multiple, inv_rows=len(tables[2]),
                               inv_missing_reported=report["inv"]["missing_rows"],
                               inv_ambiguous_reported=report["inv"]["ambiguous_rows"],
                               inv_orphan_cases=report["inv"]["orphan_cases"])
                    if on_missing == "keep":
                        resolved = {k: v[~v["PO_NUMBER"].astype(str).str.startswith("UNLINKED:")]
                                    for k, v in resolved.items()}
                    row.update(_linking_scores(resolved, truth))
                    grid.append(row)
            print(f"linking grid missing={missing} reuse={reuse}", flush=True)
    pd.DataFrame(grid).to_csv(OUT / "linking_correctness.csv", index=False)

    scaling = []
    for n_po in (10_000, 50_000, 100_000, 250_000, 500_000):
        tables, _ = p2p_tables(n_po, 0.05, 0.05)
        cfg = _config("drop", "first")
        rows = sum(len(t) for t in tables)
        times = {"link": [], "imperative_merge": [], "mapping_dfg": []}
        for rep in range(4):
            gc.collect()
            t0 = time.perf_counter()
            resolve_case_ids(dict(zip(LINK_CONFIG["tables"], tables)), cfg, {})
            t1 = time.perf_counter()
            imperative_link(tables)
            t2 = time.perf_counter()
            log = apply_mapping_vectorized(tables, cfg)
            discover_dfg(log)
            t3 = time.perf_counter()
            del log
            if rep:
                times["link"].append(t1 - t0)
                times["imperative_merge"].append(t2 - t1)
                times["mapping_dfg"].append(t3 - t2)
        scaling.append(dict(po=n_po, rows=rows, **{f"{k}_s": float(np.median(v)) for k, v in times.items()}))
        print(f"linking scaling po={n_po:>7,} rows={rows:>9,}", flush=True)
    sc = pd.DataFrame(scaling)
    fit = {}
    for col in ("link_s", "imperative_merge_s", "mapping_dfg_s"):
        fit[col] = float(np.polyfit(np.log10(sc["rows"]), np.log10(sc[col]), 1)[0])
    sc.to_csv(OUT / "linking_scaling.csv", index=False)
    (OUT / "linking_scaling_fit.json").write_text(json.dumps(fit, indent=2) + "\n")


# ------------------------------------------------------------------- streaming

def _arrival_order(df, late_share, max_delay_h, seed):
    rng = np.random.default_rng(seed)
    delay = np.where(rng.random(len(df)) < late_share,
                     rng.uniform(0, max_delay_h, len(df)), 0.0)
    arrival = df["timestamp"] + pd.to_timedelta(delay, unit="h")
    order = np.argsort(arrival.to_numpy(), kind="stable")
    return df.iloc[order].reset_index(drop=True)


def _batch_dfg(df):
    s = df.sort_values(["case_id", "timestamp"], kind="mergesort")
    same = s["case_id"].to_numpy()[1:] == s["case_id"].to_numpy()[:-1]
    a = s["activity"].to_numpy()
    return Counter(zip(a[:-1][same], a[1:][same]))


def _rel_error(edges, truth):
    keys = set(edges) | set(truth)
    return sum(abs(edges.get(k, 0) - truth.get(k, 0)) for k in keys) / sum(truth.values())


def _run_stream(kind, events, lateness_h):
    if kind == "erp_pm_streaming":
        s = StreamingDFG(allowed_lateness=timedelta(hours=lateness_h),
                         end_activities={"Process Payment"},
                         idle_timeout=timedelta(days=60))
        add = s.add
    else:
        from pm4py.streaming.algo.discovery.dfg import algorithm as pm_stream
        s = pm_stream.apply()

        def add(case, act, ts):
            s.receive({"case:concept:name": case, "concept:name": act, "time:timestamp": ts})
    lat = np.empty(len(events))
    peak_open = peak_ids = 0
    t_start = time.perf_counter()
    for i, (case, act, ts) in enumerate(events):
        t0 = time.perf_counter()
        add(case, act, ts)
        lat[i] = time.perf_counter() - t0
        if kind == "erp_pm_streaming" and i % 1000 == 0:
            peak_open = max(peak_open, s.open_cases)
            peak_ids = max(peak_ids, s.retained_deleted_ids)
    total = time.perf_counter() - t_start
    if kind == "erp_pm_streaming":
        edges = dict(s.edges)
        extra = dict(dropped=s.late_events_dropped, corrected=s.late_events_corrected,
                     open_cases_end=s.open_cases, peak_open_cases=peak_open, peak_retained_ids=peak_ids,
                     cases_in_state_end=s.open_cases + s.retained_deleted_ids)
    else:
        edges = s.get()[0]
        extra = dict(dropped=0, corrected=0, open_cases_end=len(s.case_dict),
                     peak_open_cases=len(s.case_dict), peak_retained_ids=0,
                     cases_in_state_end=len(s.case_dict))
    return edges, total, lat, extra


def exp_streaming(cases=20_000, seed=42):
    df = r1.p2p_log(cases, seed=seed)
    truth = _batch_dfg(df)
    rows = []
    for late_share in (0.0, 0.1, 0.3):
        arr = _arrival_order(df, late_share, max_delay_h=48, seed=seed)
        events = list(zip(arr["case_id"], arr["activity"], arr["timestamp"]))
        for kind, lateness in (("erp_pm_streaming", 0), ("erp_pm_streaming", 24),
                               ("erp_pm_streaming", 96), ("pm4py_streaming", None)):
            edges, total, lat, extra = _run_stream(kind, events, lateness or 0)
            # Memory in a separate pass so that tracing does not distort the timing.
            gc.collect()
            tracemalloc.start()
            _run_stream(kind, events, lateness or 0)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            rows.append(dict(events=len(events), cases=cases, late_share=late_share, max_delay_h=48,
                             tool=kind, allowed_lateness_h=lateness, events_per_s=len(events) / total,
                             latency_p50_us=float(np.percentile(lat, 50) * 1e6),
                             latency_p99_us=float(np.percentile(lat, 99) * 1e6),
                             traced_peak_mb=peak / 2**20, dfg_relative_error=_rel_error(edges, truth),
                             dfg_equal=edges == dict(truth), **extra))
            print(f"streaming late={late_share} {kind} L={lateness} "
                  f"err={rows[-1]['dfg_relative_error']:.4f}", flush=True)
    pd.DataFrame(rows).to_csv(OUT / "streaming.csv", index=False)


# -------------------------------------------------------------------- parallel

def exp_parallel(sizes=(100_000, 250_000, 500_000), workers=(1, 2, 4), n_timed=3, seed=42):
    rows = []
    for size in sizes:
        df = r1.p2p_log(size, seed=seed)
        _run_parallel_case(rows, f"synthetic P2P, {size:,} cases", [df], r1.SINGLE_TABLE, workers, n_timed)
        del df
        gc.collect()
    data = r1.ROOT / "experiments" / "data"
    names = ["po_creation", "goods_receipt", "invoice_receipt"]
    act = {"po_creation": "Create Purchase Order Item", "goods_receipt": "Record Goods Receipt",
           "invoice_receipt": "Record Invoice Receipt"}
    tables = [pd.read_csv(data / f"bpi2019_{n}.csv", dtype={"case_id": str}) for n in names]
    cfg = {"case_id": "case_id", "tables": {n: {"entity_id": "case_id", "activity": f"'{act[n]}'",
                                                "timestamp": "timestamp"} for n in names}}
    _run_parallel_case(rows, "BPI 2019, three tables", tables, cfg, workers, n_timed)
    out = pd.DataFrame(rows)
    base = out[out.workers == 1].set_index("dataset")["total_s"]
    out["speedup"] = out["dataset"].map(base) / out["total_s"]
    out["efficiency"] = out["speedup"] / out["workers"]
    out.to_csv(OUT / "parallel.csv", index=False)


def _summary(result):
    dfg, starts, ends = result
    return {k: d["frequency"] for k, d in dfg.get_edges().items()}, starts, ends


def _run_parallel_case(rows, name, tables, cfg, workers, n_timed):
    ref = _summary((lambda log: discover_dfg(log))(apply_mapping_vectorized(tables, cfg)))
    n_events = sum(len(t) for t in tables)
    for w in workers:
        phases, totals, same = [], [], None
        for rep in range(n_timed + 1):
            gc.collect()
            tm = {}
            t0 = time.perf_counter()
            res = discover_dfg_partitioned(tables, cfg, w, timings=tm)
            total = time.perf_counter() - t0
            if rep == 0:
                same = _summary(res) == ref
            else:
                totals.append(total)
                phases.append(tm)
            del res
        ph = pd.DataFrame(phases).median()
        rows.append(dict(dataset=name, events=n_events, workers=w, total_s=float(np.median(totals)),
                         link_s=ph["link"], partition_s=ph["partition"], workers_s=ph["workers"],
                         merge_s=ph["merge"], same_graph_as_sequential=same))
        print(f"parallel {name} workers={w} total={rows[-1]['total_s']:.2f}s same={same}", flush=True)


EXPERIMENTS = {"timing_seeds": exp_timing_seeds, "gc": exp_gc, "memory_large": exp_memory_large,
               "linking": exp_linking, "streaming": exp_streaming, "parallel": exp_parallel}

if __name__ == "__main__":
    r1.run_experiments(EXPERIMENTS, sys.argv[1:] or ["all"])
