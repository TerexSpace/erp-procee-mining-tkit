"""
Experiments for the first revision of the Journal of Supercomputing manuscript.

    python experiments/revision_r1.py all            # everything below
    python experiments/revision_r1.py timing         # same-task timing, result equality, statistics
    python experiments/revision_r1.py memory         # peak memory
    python experiments/revision_r1.py quality        # held-out fitness and precision
    python experiments/revision_r1.py workflows      # workflow variants
    python experiments/revision_r1.py loc            # code-line counts
    python experiments/revision_r1.py bpi            # BPI 2019 tables in experiments/data
    python experiments/revision_r1.py bpi_scaling    # BPI 2019 case subsets, scaling slope

Outputs go to experiments/results/revision1/. Every experiment records the
git commit, package versions and machine in <experiment>_environment.json.

Tools compared on the same task, from the same input DataFrame
(case_id, activity, timestamp):
  erp_pm        apply_mapping_vectorized -> EventLog ; discover_dfg
  pm4py_object  convert_timestamp_columns_in_df + stable sort by case and time
                + log_converter -> EventLog ; dfg_discovery.apply
  pm4py_frame   pm4py.format_dataframe -> DataFrame ; pm4py.discover_dfg
Each tool's two stages ("log" and "graph") are timed separately and the
resulting directly-follows graphs, start and end activities are compared.

Timing: one warm-up run, then N_TIMED timed runs; within each run the tool
order is shuffled. Paired comparisons use the exact two-sided Wilcoxon
signed-rank test.

Quality: each log is split by case into 70% discovery and 30% evaluation,
five times with different seeds. Both tools discover a Petri net with the
Heuristics Miner on the discovery part. Both nets are scored on the
evaluation part with the same pm4py evaluators: token-based replay fitness
and ETC (token-based replay) precision.
"""

import gc
import json
import os

os.environ.setdefault("TQDM_DISABLE", "1")   # pm4py progress bars
import platform
import pickle
import random
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pm4py  # noqa: E402
from pm4py.algo.discovery.dfg import algorithm as dfg_discovery  # noqa: E402
from pm4py.algo.discovery.heuristics import algorithm as pm_heuristics  # noqa: E402
from pm4py.objects.conversion.log import converter as log_converter  # noqa: E402
from pm4py.objects.log.util import dataframe_utils  # noqa: E402

from erp_processminer.conformance.token_replay import calculate_conformance  # noqa: E402
from erp_processminer.discovery.directly_follows import discover_dfg  # noqa: E402
from erp_processminer.discovery.heuristics_miner import discover_petri_net_with_heuristics  # noqa: E402
from erp_processminer.integration.pm4py_adapter import to_pm4py_petri_net  # noqa: E402
from erp_processminer.io_erp.mappings import apply_mapping_vectorized  # noqa: E402

OUT = ROOT / "experiments" / "results" / "revision1"
SIZES = [100, 500, 1_000, 5_000, 10_000, 50_000, 100_000]
N_TIMED = 10
TOOLS = ("erp_pm", "pm4py_object", "pm4py_frame")
P2P = ["Create Purchase Requisition", "Approve Requisition", "Create Purchase Order",
       "Send PO to Vendor", "Receive Goods", "Verify Quality", "Record Invoice", "Process Payment"]
SINGLE_TABLE = {"case_id": "case_id",
                "tables": {"events": {"entity_id": "case_id", "activity": "activity",
                                      "timestamp": "timestamp"}}}


# --------------------------------------------------------------------------- data

def p2p_log(num_cases, skip_prob=None, rep_prob=None, seed=42):
    """The paper's synthetic P2P logs, generated exactly as in legacy_v0/comparative_study.py.

    Without noise arguments this is ``generate_synthetic_event_log`` (RQ1-RQ3:
    10% of cases skip one non-boundary activity, 5% repeat one activity). With
    noise arguments it is ``_generate_with_noise`` (RQ4). Both seed Python's
    global random generator, so the event counts match the paper's tables.
    """
    random.seed(seed)
    np.random.seed(seed)
    rows = []
    base = datetime(2023, 1, 1)
    default = skip_prob is None
    skip_prob = 0.10 if default else skip_prob
    rep_prob = 0.05 if default else rep_prob
    for i in range(num_cases):
        cid = f"PO-{i + 1:07d}"
        t = base + timedelta(days=random.randint(0, 365))
        path = P2P.copy()
        if default:
            if random.random() < skip_prob:
                path.pop(random.randint(1, len(path) - 2))
            if random.random() < rep_prob:
                k = random.randint(0, len(path) - 1)
                path.insert(k + 1, path[k])
        else:
            if random.random() < skip_prob and len(path) > 3:
                path.pop(random.randint(1, len(path) - 2))
            if random.random() < rep_prob:
                k = random.randint(0, len(path) - 1)
                path.insert(k + 1, path[k])
        for act in path:
            rows.append((cid, act, t))
            if default:   # the original draws resource and department here
                random.randint(1, 10)
                random.choice(["Procurement", "Finance", "Warehouse"])
            t += timedelta(hours=random.randint(1, 72))
    df = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def workflow_log(num_cases, n_types, length, skip_rate, repeat_rate, seed=42):
    """Synthetic workflow with *length* steps drawn from *n_types* activity types.

    The reference process is a sequence of steps; each step is an exclusive
    choice between max(2, ceil(n_types / length)) activity types, chosen
    uniformly. The types are dealt to the steps round-robin from a shuffled
    list, so every type belongs to at least one step. In each case every step
    is skipped with probability *skip_rate* and, if executed, repeated with
    probability *repeat_rate*.
    """
    rng = random.Random(seed)
    types = [f"A{k:03d}" for k in range(n_types)]
    width = max(2, -(-n_types // length))
    pool = types[:]
    rng.shuffle(pool)
    while len(pool) < width * length:
        extra = types[:]
        rng.shuffle(extra)
        pool += extra
    steps = [pool[s * width:(s + 1) * width] for s in range(length)]
    for t in types:                      # guarantee: every type appears
        if not any(t in st for st in steps):
            steps[rng.randrange(length)].append(t)
    rows = []
    base = datetime(2023, 1, 1)
    for i in range(num_cases):
        cid = f"C-{i + 1:07d}"
        t = base + timedelta(minutes=rng.randint(0, 525_600))
        for alternatives in steps:
            if rng.random() < skip_rate:
                continue
            act = rng.choice(alternatives)
            for _ in range(2 if rng.random() < repeat_rate else 1):
                rows.append((cid, act, t))
                t += timedelta(minutes=rng.randint(10, 600))
    return pd.DataFrame(rows, columns=["case_id", "activity", "timestamp"])


# -------------------------------------------------------------------- pipelines

def _pm_columns(df):
    return df.rename(columns={"case_id": "case:concept:name", "activity": "concept:name",
                              "timestamp": "time:timestamp"})


def _pm4py_eventlog(pm_df):
    """pm4py EventLog path. log_converter keeps the input row order, so the
    rows are first sorted by case and timestamp (stable, as ERP-PM does);
    without this, tables stacked one after another give wrong traces."""
    pm_df = dataframe_utils.convert_timestamp_columns_in_df(pm_df)
    pm_df = pm_df.sort_values(["case:concept:name", "time:timestamp"], kind="mergesort")
    return log_converter.apply(pm_df)


def run_tool(tool, df):
    """Return ((log_seconds, graph_seconds), (edges, starts, ends)) for one run."""
    if tool == "erp_pm":
        t0 = time.perf_counter()
        log = apply_mapping_vectorized([df], SINGLE_TABLE)
        t1 = time.perf_counter()
        dfg, starts, ends = discover_dfg(log)
        t2 = time.perf_counter()
        edges = {k: v["frequency"] for k, v in dfg.get_edges().items()}
        return (t1 - t0, t2 - t1), (edges, dict(starts), dict(ends))
    pm_df = _pm_columns(df).copy()
    if tool == "pm4py_object":
        t0 = time.perf_counter()
        log = _pm4py_eventlog(pm_df)
        t1 = time.perf_counter()
        edges = dfg_discovery.apply(log)
        t2 = time.perf_counter()
        starts = pm4py.get_start_activities(log)
        ends = pm4py.get_end_activities(log)
        return (t1 - t0, t2 - t1), (dict(edges), dict(starts), dict(ends))
    if tool == "pm4py_frame":
        t0 = time.perf_counter()
        frame = pm4py.format_dataframe(pm_df, case_id="case:concept:name",
                                       activity_key="concept:name", timestamp_key="time:timestamp")
        t1 = time.perf_counter()
        edges, starts, ends = pm4py.discover_dfg(frame)
        t2 = time.perf_counter()
        return (t1 - t0, t2 - t1), (dict(edges), dict(starts), dict(ends))
    raise ValueError(tool)


def _exact_wilcoxon(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if np.all(a == b):
        return 1.0
    return float(wilcoxon(a, b, alternative="two-sided", method="exact").pvalue)


# ------------------------------------------------------------------ experiments

def exp_timing(sizes=SIZES, n_timed=N_TIMED):
    raw, summary, equal = [], [], []
    for size in sizes:
        df = p2p_log(size)
        n_events = len(df)
        order_rng = random.Random(size)
        results = {}
        for rep in range(n_timed + 1):
            tools = list(TOOLS)
            order_rng.shuffle(tools)
            for tool in tools:
                gc.collect()
                (t_log, t_graph), res = run_tool(tool, df)
                if rep == 0:
                    results[tool] = res
                    continue
                raw.append(dict(cases=size, events=n_events, tool=tool, run=rep,
                                log_s=t_log, graph_s=t_graph, total_s=t_log + t_graph))
        ref = results["erp_pm"]
        for tool in TOOLS[1:]:
            other = results[tool]
            equal.append(dict(cases=size, events=n_events, tool=tool,
                              same_edges=ref[0] == other[0], same_starts=ref[1] == other[1],
                              same_ends=ref[2] == other[2], edges=len(ref[0])))
        frame = pd.DataFrame([r for r in raw if r["cases"] == size])
        for stage in ("log_s", "graph_s", "total_s"):
            wide = frame.pivot(index="run", columns="tool", values=stage)
            row = dict(cases=size, events=n_events, stage=stage[:-2])
            for tool in TOOLS:
                row[f"{tool}_mean_s"] = wide[tool].mean()
                row[f"{tool}_sd_s"] = wide[tool].std(ddof=1)
                row[f"{tool}_events_per_s"] = (n_events / wide[tool]).mean()
            for tool in TOOLS[1:]:
                row[f"p_erp_vs_{tool}"] = _exact_wilcoxon(wide["erp_pm"], wide[tool])
                row[f"erp_faster_runs_vs_{tool}"] = int((wide["erp_pm"] < wide[tool]).sum())
            summary.append(row)
        print(f"timing  cases={size:>7,}  events={n_events:>8,}  done", flush=True)
    pd.DataFrame(raw).to_csv(OUT / "timing_raw.csv", index=False)
    pd.DataFrame(summary).to_csv(OUT / "timing_summary.csv", index=False)
    pd.DataFrame(equal).to_csv(OUT / "timing_equal_results.csv", index=False)


_MEMORY_CHILD = r'''
import gc, os, pickle, sys, threading, time, tracemalloc
sys.path.insert(0, sys.argv[3])
import psutil
from revision_r1 import run_tool_keep
df = pickle.load(open(sys.argv[2], "rb"))
gc.collect()
proc = psutil.Process()
rss0 = proc.memory_info().rss
# Peak resident memory of the pipeline alone. On Linux, writing 5 to
# clear_refs resets the kernel's peak (VmHWM); elsewhere a thread samples
# the resident size every millisecond.
reset = False
try:
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")
    reset = True
except OSError:
    pass
peak_sampled = [rss0]
stop = threading.Event()
def sample():
    while not stop.is_set():
        peak_sampled[0] = max(peak_sampled[0], proc.memory_info().rss)
        time.sleep(0.001)
sampler = threading.Thread(target=sample, daemon=True)
sampler.start()
tracemalloc.start()
out = run_tool_keep(sys.argv[1], df)
_, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
stop.set(); sampler.join()
rss_peak = peak_sampled[0]
if reset:
    with open("/proc/self/status") as f:
        hwm = [l for l in f if l.startswith("VmHWM:")][0]
    rss_peak = max(rss_peak, int(hwm.split()[1]) * 1024)
print(peak, rss0, rss_peak)
'''


def run_tool_keep(tool, df):
    """Run both stages and return the log and graph, so both count as alive at the peak."""
    if tool == "erp_pm":
        log = apply_mapping_vectorized([df], SINGLE_TABLE)
        return log, discover_dfg(log)
    pm_df = _pm_columns(df).copy()
    if tool == "pm4py_object":
        log = _pm4py_eventlog(pm_df)
        return log, dfg_discovery.apply(log)
    frame = pm4py.format_dataframe(pm_df, case_id="case:concept:name",
                                   activity_key="concept:name", timestamp_key="time:timestamp")
    return frame, pm4py.discover_dfg(frame)


def exp_memory(sizes=SIZES, repeats=3, tag=""):
    """Peak memory per tool and size, each measurement in a fresh process.

    traced_peak_mb: peak of memory allocated through Python and NumPy while the
                    pipeline runs (tracemalloc), above the loaded input.
    rss_peak_mb:    peak resident set size while the pipeline runs (input included).
    rss_increase_mb: rss_peak minus the resident size just before the pipeline.
    """
    rows = []
    # The pickle is written by this process just below and read back by the
    # child process; it never comes from outside, so loading it is safe.
    tmp = OUT / "_memory_input.pkl"
    child = OUT / "_memory_child.py"
    child.write_text(_MEMORY_CHILD)
    for size in sizes:
        df = p2p_log(size)
        with open(tmp, "wb") as f:
            pickle.dump(df, f)
        for tool in TOOLS:
            for r in range(repeats):
                res = subprocess.run([sys.executable, str(child), tool, str(tmp), str(Path(__file__).parent)],
                                     capture_output=True, text=True, check=True)
                peak, rss0, rss_peak = map(int, res.stdout.split()[-3:])
                rows.append(dict(cases=size, events=len(df), tool=tool, repeat=r + 1,
                                 traced_peak_mb=peak / 2**20, rss_before_mb=rss0 / 2**20,
                                 rss_peak_mb=rss_peak / 2**20, rss_increase_mb=(rss_peak - rss0) / 2**20))
        print(f"memory  cases={size:>7,}  done", flush=True)
    tmp.unlink(missing_ok=True)
    child.unlink(missing_ok=True)
    raw = pd.DataFrame(rows)
    raw.to_csv(OUT / f"memory_raw{tag}.csv", index=False)
    raw.groupby(["cases", "events", "tool"], as_index=False)[
        ["traced_peak_mb", "rss_peak_mb", "rss_increase_mb"]].median().to_csv(
        OUT / f"memory_summary{tag}.csv", index=False)


def _split_cases(df, seed, train_share=0.7):
    cases = df["case_id"].drop_duplicates().to_numpy()
    rng = np.random.default_rng(seed)
    rng.shuffle(cases)
    cut = int(len(cases) * train_share)
    train = set(cases[:cut])
    mask = df["case_id"].isin(train)
    return df[mask], df[~mask]


def _pm4py_log(df):
    return _pm4py_eventlog(_pm_columns(df).copy())


def quality_scores(df, seeds=(1, 2, 3, 4, 5)):
    """Held-out fitness and precision for both tools, same evaluator for both."""
    rows = []
    for seed in seeds:
        train, test = _split_cases(df, seed)
        test_log = _pm4py_log(test)

        erp_net = discover_petri_net_with_heuristics(apply_mapping_vectorized([train], SINGLE_TABLE))
        erp_pm_net = to_pm4py_petri_net(erp_net)
        own_fitness, _ = calculate_conformance(apply_mapping_vectorized([test], SINGLE_TABLE), erp_net)

        pm_net = pm_heuristics.apply(_pm4py_log(train))

        for tool, (net, im, fm) in (("erp_pm", erp_pm_net), ("pm4py", pm_net)):
            fit = pm4py.fitness_token_based_replay(test_log, net, im, fm)
            prec = pm4py.precision_token_based_replay(test_log, net, im, fm)
            f_avg = fit["average_trace_fitness"]
            rows.append(dict(seed=seed, tool=tool, train_cases=train["case_id"].nunique(),
                             test_cases=test["case_id"].nunique(),
                             fitness=f_avg, log_fitness=fit["log_fitness"],
                             perfectly_fitting_share=fit["perc_fit_traces"] / 100, precision=prec,
                             f_score=2 * f_avg * prec / (f_avg + prec) if f_avg + prec else 0.0,
                             places=len(net.places), transitions=len(net.transitions),
                             own_token_replay_fitness=own_fitness if tool == "erp_pm" else np.nan))
    return rows


def _summarise_quality(raw, keys):
    metrics = ["fitness", "log_fitness", "precision", "f_score", "perfectly_fitting_share"]
    agg = raw.groupby(keys + ["tool"])[metrics].agg(["mean", "std"])
    agg.columns = [f"{m}_{s}" for m, s in agg.columns]
    return agg.reset_index()


def exp_quality(sizes=(500, 1_000, 5_000, 10_000, 50_000)):
    noise = [(0.00, 0.00, "0%"), (0.10, 0.05, "15%"), (0.20, 0.10, "30%")]
    rows = []
    for skip, rep, label in noise:
        for size in sizes:
            for r in quality_scores(p2p_log(size, skip, rep)):
                rows.append(dict(noise=label, skip_prob=skip, repeat_prob=rep, cases=size, **r))
            print(f"quality noise={label:>3} cases={size:>6,} done", flush=True)
    raw = pd.DataFrame(rows)
    raw.to_csv(OUT / "quality_raw.csv", index=False)
    _summarise_quality(raw, ["noise", "cases"]).to_csv(OUT / "quality_summary.csv", index=False)


WORKFLOWS = [
    # name, n_types, length, skip_rate, repeat_rate
    ("baseline", 8, 8, 0.05, 0.05),
    ("long cases (20 steps)", 8, 20, 0.05, 0.05),
    ("long cases (50 steps)", 8, 50, 0.05, 0.05),
    ("30 activity types", 30, 8, 0.05, 0.05),
    ("100 activity types", 100, 8, 0.05, 0.05),
    ("no skips or repeats", 8, 8, 0.00, 0.00),
    ("frequent skips (20%)", 8, 8, 0.20, 0.05),
    ("frequent repeats (20%)", 8, 8, 0.05, 0.20),
]


def exp_workflows(cases=10_000, n_timed=5):
    timing, quality = [], []
    for name, n_types, length, skip, rep in WORKFLOWS:
        df = workflow_log(cases, n_types, length, skip, rep)
        times = {t: [] for t in TOOLS}
        for run in range(n_timed + 1):
            for tool in random.Random(run).sample(TOOLS, len(TOOLS)):
                (a, b), _ = run_tool(tool, df)
                if run:
                    times[tool].append(a + b)
        row = dict(workflow=name, activity_types=n_types, steps=length, skip_rate=skip,
                   repeat_rate=rep, cases=cases, events=len(df),
                   mean_case_length=len(df) / cases, distinct_activities=df["activity"].nunique())
        for tool in TOOLS:
            row[f"{tool}_events_per_s"] = float(np.mean([len(df) / t for t in times[tool]]))
        timing.append(row)
        for r in quality_scores(df, seeds=(1, 2, 3)):
            quality.append(dict(workflow=name, **r))
        print(f"workflow {name:<24} events={len(df):>8,} done", flush=True)
    pd.DataFrame(timing).to_csv(OUT / "workflows_timing.csv", index=False)
    raw = pd.DataFrame(quality)
    raw.to_csv(OUT / "workflows_quality_raw.csv", index=False)
    _summarise_quality(raw, ["workflow"]).to_csv(OUT / "workflows_quality_summary.csv", index=False)


def exp_loc():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cs", ROOT / "experiments" / "legacy_v0" / "comparative_study.py")
    cs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cs)
    rows = []
    for sc in cs._SCENARIOS:
        imp = cs._count_executable_lines(sc["imperative"])
        # The configuration block also holds the apply_mapping call, which is Python.
        cfg_lines = [l for l in sc["erp_pm_config"].splitlines() if l.strip() and not l.strip().startswith("#")]
        calls = [l for l in cfg_lines if l.lstrip().startswith("log =")]
        cfg = len(cfg_lines) - len(calls)
        code = cs._count_executable_lines(sc["erp_pm_code"]) + len(calls)
        rows.append(dict(scenario=sc["name"], description=sc["description"], imperative_python=imp,
                         erp_pm_python=code, erp_pm_configuration=cfg, erp_pm_total=code + cfg,
                         reduction_total_pct=round((imp - code - cfg) / imp * 100, 1),
                         reduction_python_only_pct=round((imp - code) / imp * 100, 1)))
    pd.DataFrame(rows).to_csv(OUT / "loc_table.csv", index=False)
    sc = cs._SCENARIOS[0]
    (OUT / "loc_example_simple_p2p.md").write_text(
        f"# {sc['name']} — {sc['description']}\n\n## Imperative (pandas) implementation\n\n```python\n"
        f"{sc['imperative'].strip()}\n```\n\n## ERP-ProcessMiner: configuration (and the mapping call)\n\n```python\n"
        f"{sc['erp_pm_config'].strip()}\n```\n\n## ERP-ProcessMiner: Python code\n\n```python\n"
        f"{sc['erp_pm_code'].strip()}\n```\n\nCounting rule: non-blank lines that are not comments.\n")


def exp_bpi(n_timed=5):
    data = ROOT / "experiments" / "data"
    names = ["po_creation", "goods_receipt", "invoice_receipt"]
    activity = {"po_creation": "Create Purchase Order Item", "goods_receipt": "Record Goods Receipt",
                "invoice_receipt": "Record Invoice Receipt"}
    tables = [pd.read_csv(data / f"bpi2019_{n}.csv", dtype={"case_id": str}) for n in names]
    flat = pd.concat([t.assign(activity=activity[n]) for n, t in zip(names, tables)], ignore_index=True)
    flat["timestamp"] = pd.to_datetime(flat["timestamp"])
    stats = dict(events=len(flat), cases=int(flat["case_id"].nunique()),
                 activity_types=int(flat["activity"].nunique()),
                 events_per_activity={a: int(n) for a, n in flat["activity"].value_counts().items()},
                 cases_with_all_three=int((flat.groupby("case_id")["activity"].nunique() == 3).sum()))
    config = {"case_id": "case_id", "tables": {n: {"entity_id": "case_id", "activity": f"'{activity[n]}'",
                                                   "timestamp": "timestamp"} for n in names}}
    times = {t: [] for t in ("erp_pm_multitable",) + TOOLS}
    results = {}
    for run in range(n_timed + 1):
        t0 = time.perf_counter()
        log = apply_mapping_vectorized(tables, config)
        t1 = time.perf_counter()
        dfg, s, e = discover_dfg(log)
        t2 = time.perf_counter()
        if run:
            times["erp_pm_multitable"].append((t1 - t0, t2 - t1))
        else:
            results["erp_pm_multitable"] = ({k: v["frequency"] for k, v in dfg.get_edges().items()}, dict(s), dict(e))
        for tool in TOOLS:
            (a, b), res = run_tool(tool, flat)
            if run:
                times[tool].append((a, b))
            else:
                results[tool] = res
    rows = []
    for tool, ts in times.items():
        ts = np.array(ts)
        rows.append(dict(tool=tool, events=len(flat), log_mean_s=ts[:, 0].mean(), graph_mean_s=ts[:, 1].mean(),
                         total_mean_s=ts.sum(1).mean(), total_sd_s=ts.sum(1).std(ddof=1),
                         events_per_s=float(np.mean(len(flat) / ts.sum(1))),
                         same_graph_as_erp_pm=results[tool] == results["erp_pm_multitable"]))
    pd.DataFrame(rows).to_csv(OUT / "bpi_timing.csv", index=False)
    q = pd.DataFrame(quality_scores(flat))
    q.to_csv(OUT / "bpi_quality_raw.csv", index=False)
    _summarise_quality(q.assign(dataset="BPI 2019 (3 activities)"), ["dataset"]).to_csv(
        OUT / "bpi_quality_summary.csv", index=False)
    (OUT / "bpi_filtered_stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("bpi done", flush=True)


def exp_bpi_scaling(fractions=(0.01, 0.02, 0.05, 0.1, 0.25, 0.5, 1.0), n_timed=5, seed=42):
    """ERP-PM multi-table time on random case subsets of the BPI 2019 tables (1% to 100%)."""
    data = ROOT / "experiments" / "data"
    names = ["po_creation", "goods_receipt", "invoice_receipt"]
    activity = {"po_creation": "Create Purchase Order Item", "goods_receipt": "Record Goods Receipt",
                "invoice_receipt": "Record Invoice Receipt"}
    tables = [pd.read_csv(data / f"bpi2019_{n}.csv", dtype={"case_id": str}) for n in names]
    config = {"case_id": "case_id", "tables": {n: {"entity_id": "case_id", "activity": f"'{activity[n]}'",
                                                   "timestamp": "timestamp"} for n in names}}
    cases = np.array(sorted(tables[0]["case_id"].unique()))
    np.random.default_rng(seed).shuffle(cases)
    rows = []
    for frac in fractions:
        keep = set(cases[:max(1, int(round(frac * len(cases))))])
        sub = [t[t["case_id"].isin(keep)].reset_index(drop=True) for t in tables]
        n_events = sum(len(t) for t in sub)
        times = []
        for run in range(n_timed + 1):
            t0 = time.perf_counter()
            discover_dfg(apply_mapping_vectorized(sub, config))
            if run:
                times.append(time.perf_counter() - t0)
        rows.append(dict(fraction=frac, cases=len(keep), events=n_events, mean_s=float(np.mean(times)),
                         sd_s=float(np.std(times, ddof=1)), events_per_s=float(np.mean([n_events / t for t in times]))))
    df = pd.DataFrame(rows)
    x, y = np.log10(df["events"]), np.log10(df["mean_s"])
    (b, a_), cov = np.polyfit(x, y, 1, cov=True)
    r2 = 1 - ((y - (a_ + b * x)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    df.to_csv(OUT / "bpi_scaling.csv", index=False)
    (OUT / "bpi_scaling_fit.json").write_text(json.dumps(dict(slope=float(b), se=float(np.sqrt(cov[0, 0])),
                                                              r2=float(r2)), indent=2) + "\n")
    print("bpi scaling done", flush=True)


def _cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


def _git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def write_environment(experiment, started_utc, finished_utc):
    """Record where and how one experiment ran, in <experiment>_environment.json."""
    env = dict(experiment=experiment, command=" ".join([Path(sys.argv[0]).name] + sys.argv[1:]),
               started_utc=started_utc, finished_utc=finished_utc,
               git_commit=_git("rev-parse", "HEAD"), git_dirty=bool(_git("status", "--porcelain")),
               python=platform.python_version(), platform=platform.platform(),
               cpu_model=_cpu_model(), cpu_count=os.cpu_count(),
               packages={p: metadata.version(p) for p in ("pandas", "numpy", "scipy", "pm4py", "networkx")})
    try:
        import psutil
        env["memory_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except ImportError:
        pass
    (OUT / f"{experiment}_environment.json").write_text(json.dumps(env, indent=2) + "\n")


def run_experiments(experiments, chosen):
    OUT.mkdir(parents=True, exist_ok=True)
    for name in (experiments if chosen == ["all"] else chosen):
        started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        experiments[name]()
        write_environment(name, started, datetime.now(timezone.utc).isoformat(timespec="seconds"))


EXPERIMENTS = {"timing": exp_timing, "memory": exp_memory, "quality": exp_quality,
               "workflows": exp_workflows, "loc": exp_loc, "bpi": exp_bpi,
               "bpi_scaling": exp_bpi_scaling}

if __name__ == "__main__":
    run_experiments(EXPERIMENTS, sys.argv[1:] or ["all"])
