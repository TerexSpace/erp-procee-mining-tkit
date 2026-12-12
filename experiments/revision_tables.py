"""
Tables, figures and key numbers of the revised manuscript, generated from
experiments/results/revision1/*.csv.

    python experiments/revision_tables.py          # write figures, key_numbers.json, update the manuscript

Every generated table body sits in the manuscript between the markers
``%<GEN name>`` and ``%</GEN name>`` and is replaced on each run, so no number
in those tables is typed by hand.
"""

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results" / "revision1"
MS = ROOT / "Supercomputing_May_13th_2026" / "manuscript"
TEX = MS / "supercomputing_paper.tex"
FIG = MS / "Figures"
TOOLS = ("erp_pm", "pm4py_object", "pm4py_frame")
LABELS = {"erp_pm": "ERP-ProcessMiner", "pm4py_object": "pm4py (EventLog)",
          "pm4py_frame": "pm4py (DataFrame)"}
COLORS = {"erp_pm": "#2a78d6", "pm4py_object": "#eb6834", "pm4py_frame": "#1baf7a"}


def n(x, digits=0):
    """Number with LaTeX thousands separators."""
    s = f"{x:,.{digits}f}"
    return s.replace(",", "{,}")


def sig(x, digits=3):
    """Number with *digits* significant figures, without exponent notation."""
    from math import floor, log10
    d = max(0, digits - 1 - floor(log10(abs(x)))) if x else 0
    return n(x, d)


def ci(mean, lo, hi, d=2):
    return f"{mean:.{d}f} [{lo:.{d}f}, {hi:.{d}f}]"


def seed42_events():
    per = pd.read_csv(RES / "timing_seeds_per_dataset.csv")
    return per[per.seed == 42].groupby("cases")["events"].first()


# ----------------------------------------------------------------- tables

def tab_throughput(key):
    s = pd.read_csv(RES / "timing_seeds_summary.csv")
    ev = seed42_events()
    rows = []
    for _, r in s.iterrows():
        rows.append(" & ".join([
            n(ev[r.cases]),
            sig(r.erp_pm_s), sig(r.pm4py_object_s), sig(r.pm4py_frame_s),
            ci(r.eventlog_over_erp, r.eventlog_over_erp_ci_lo, r.eventlog_over_erp_ci_hi),
            ci(r.erp_over_frame, r.erp_over_frame_ci_lo, r.erp_over_frame_ci_hi),
            f"{100 * r.erp_pm_cv_runs_max:.0f}\\%",
        ]) + r" \\")
        key[f"t_{r.cases}"] = {t: float(r[f"{t}_s"]) for t in TOOLS}
        key[f"ratio_{r.cases}"] = dict(
            el_erp=[float(r.eventlog_over_erp), float(r.eventlog_over_erp_ci_lo),
                    float(r.eventlog_over_erp_ci_hi), float(r.eventlog_over_erp_min),
                    float(r.eventlog_over_erp_max)],
            erp_df=[float(r.erp_over_frame), float(r.erp_over_frame_ci_lo),
                    float(r.erp_over_frame_ci_hi), float(r.erp_over_frame_min),
                    float(r.erp_over_frame_max)])
    eq = pd.read_csv(RES / "timing_seeds_equal_results.csv")
    key["all_equal"] = bool(eq[["same_edges", "same_starts", "same_ends"]].all().all())
    key["equal_checks"] = int(len(eq))
    return "\n".join(rows)


def tab_profiling(key):
    per = pd.read_csv(RES / "timing_seeds_per_dataset.csv")
    med = per.groupby(["cases", "tool"])[["log_s", "graph_s", "events"]].median().reset_index()
    ev = seed42_events()
    rows = []
    for cases in sorted(med.cases.unique()):
        if cases not in (100, 1_000, 10_000, 100_000, 250_000):
            continue
        m = med[med.cases == cases].set_index("tool")
        cells = [n(ev[cases])]
        for t in TOOLS:
            cells += [n(1000 * m.loc[t, "log_s"], 1), n(1000 * m.loc[t, "graph_s"], 1)]
        rows.append(" & ".join(cells) + r" \\")
    big = med[med.cases >= 10_000]
    w = big.pivot(index="cases", columns="tool", values=["log_s", "graph_s"])
    key["prof_log_el_over_erp"] = [float((w["log_s"]["pm4py_object"] / w["log_s"]["erp_pm"]).min()),
                                   float((w["log_s"]["pm4py_object"] / w["log_s"]["erp_pm"]).max())]
    key["prof_graph_erp_over_el"] = [float((w["graph_s"]["erp_pm"] / w["graph_s"]["pm4py_object"]).min()),
                                     float((w["graph_s"]["erp_pm"] / w["graph_s"]["pm4py_object"]).max())]
    key["prof_erp_log_over_graph"] = [float((w["log_s"]["erp_pm"] / w["graph_s"]["erp_pm"]).min()),
                                      float((w["log_s"]["erp_pm"] / w["graph_s"]["erp_pm"]).max())]
    return "\n".join(rows)


def tab_slopes(key):
    sl = pd.read_csv(RES / "timing_seeds_local_slopes.csv")
    gc_ = pd.read_csv(RES / "gc_local_slopes.csv")
    rows = []
    for (f, t), g in sl.groupby(["from_events", "to_events"], sort=True):
        g = g.set_index("tool")
        cells = [f"{n(f)}--{n(t)}"]
        for tool in TOOLS:
            r = g.loc[tool]
            cells.append(ci(r.slope, r.ci_lo, r.ci_hi))
        cells.append(f"{g.iloc[0].nlogn_slope:.2f}")
        rows.append(" & ".join(cells) + r" \\")
    glob = json.loads((RES / "timing_seeds_global_slopes.json").read_text())
    key["global_slopes"] = glob
    key["local_slopes"] = {tool: sl[sl.tool == tool][["from_events", "to_events", "slope", "ci_lo", "ci_hi",
                                                     "nlogn_slope"]].values.tolist() for tool in TOOLS}
    key["gc"] = gc_.to_dict(orient="records")
    gs = pd.read_csv(RES / "gc_summary.csv")
    key["gc_summary"] = gs.to_dict(orient="records")
    return "\n".join(rows)


def tab_gc(key):
    gs = pd.read_csv(RES / "gc_summary.csv")
    sl = pd.read_csv(RES / "gc_local_slopes.csv")
    rows = []
    for tool in ("erp_pm", "pm4py_object"):
        for ev in sorted(gs.events.unique()):
            on = gs[(gs.tool == tool) & (gs.events == ev) & (gs["mode"] == "gc_on")].total_s.iloc[0]
            off = gs[(gs.tool == tool) & (gs.events == ev) & (gs["mode"] == "gc_off")].total_s.iloc[0]
            rows.append(f"{LABELS[tool]} & {n(ev)} & {on:.2f} & {off:.2f} & {100 * (on - off) / on:.0f}\\% \\\\")
        for mode in ("gc_on", "gc_off"):
            s = sl[(sl.tool == tool) & (sl["mode"] == mode)]
            key[f"gc_slopes_{tool}_{mode}"] = s.slope.round(3).tolist()
        rows.append(r"\addlinespace")
    return "\n".join(rows[:-1])


def tab_memory(key):
    m = pd.read_csv(RES / "memory_summary.csv")
    large = RES / "memory_summary_large.csv"
    if large.exists():
        m = pd.concat([m, pd.read_csv(large)], ignore_index=True)
    rows = []
    for ev, g in m.groupby("events"):
        g = g.set_index("tool")
        cells = [n(ev)] + [n(g.loc[t, "traced_peak_mb"], 1) for t in TOOLS] + \
                [n(g.loc[t, "rss_increase_mb"], 1) for t in TOOLS]
        rows.append(" & ".join(cells) + r" \\")
    key["memory"] = m.to_dict(orient="records")
    return "\n".join(rows)


def tab_quality(key):
    q = pd.read_csv(RES / "quality_summary.csv")
    order = {"0%": 0, "15%": 1, "30%": 2}
    rows, last = [], None
    for (noise, cases), g in sorted(q.groupby(["noise", "cases"]), key=lambda x: (order[x[0][0]], x[0][1])):
        g = g.set_index("tool")
        e, p = g.loc["erp_pm"], g.loc["pm4py"]
        if last is not None and noise != last:
            rows.append(r"\midrule")
        last = noise
        rows.append(" & ".join([
            noise.replace("%", r"\%"), n(cases),
            f"{e.fitness_mean:.3f} $\\pm$ {e.fitness_std:.3f}",
            f"{p.fitness_mean:.3f} $\\pm$ {p.fitness_std:.3f}",
            f"{p.fitness_mean - e.fitness_mean:.3f}",
            f"{e.precision_mean:.3f} / {p.precision_mean:.3f}",
            f"{100 * e.perfectly_fitting_share_mean:.1f}\\%",
        ]) + r" \\")
    return "\n".join(rows)


def tab_bpi_timing(key):
    b = pd.read_csv(RES / "bpi_timing.csv").set_index("tool")
    names = {"erp_pm_multitable": "ERP-PM (three tables)", "erp_pm": "ERP-PM (one table)",
             "pm4py_object": "pm4py (EventLog)", "pm4py_frame": "pm4py (DataFrame)"}
    rows = []
    for t, label in names.items():
        r = b.loc[t]
        rows.append(f"{label} & {r.log_mean_s:.2f} & {r.graph_mean_s:.2f} & "
                    f"{r.total_mean_s:.2f} $\\pm$ {r.total_sd_s:.2f} & {n(r.events_per_s)} & "
                    f"{'yes' if r.same_graph_as_erp_pm else 'no'} \\\\")
    key["bpi_timing"] = b.reset_index().to_dict(orient="records")
    fit = json.loads((RES / "bpi_scaling_fit.json").read_text())
    sc = pd.read_csv(RES / "bpi_scaling.csv")
    key["bpi_scaling"] = dict(fit, eps_first=float(sc.events_per_s.iloc[0]),
                              eps_last=float(sc.events_per_s.iloc[-1]))
    return "\n".join(rows)


def tab_bpi_quality(key):
    q = pd.read_csv(RES / "bpi_quality_summary.csv").set_index("tool")
    rows = []
    for t, label in (("erp_pm", "ERP-PM"), ("pm4py", "pm4py")):
        r = q.loc[t]
        rows.append(f"{label} & {r.fitness_mean:.3f} $\\pm$ {r.fitness_std:.3f} & {r.precision_mean:.3f} & "
                    f"{r.f_score_mean:.3f} & {100 * r.perfectly_fitting_share_mean:.1f}\\% \\\\")
    key["bpi_quality"] = q.reset_index().to_dict(orient="records")
    return "\n".join(rows)


def tab_workflows(key):
    w = pd.read_csv(RES / "workflows_timing.csv")
    rows = []
    for _, r in w.iterrows():
        rows.append(f"{r.workflow.replace('%', chr(92) + '%')} & {n(r.events)} & {r.mean_case_length:.1f} & "
                    f"{r.distinct_activities} & {n(r.erp_pm_events_per_s)} & {n(r.pm4py_object_events_per_s)} & "
                    f"{n(r.pm4py_frame_events_per_s)} \\\\")
    key["workflows_timing"] = w.to_dict(orient="records")
    return "\n".join(rows)


def tab_workflows_quality(key):
    w = pd.read_csv(RES / "workflows_timing.csv")
    q = pd.read_csv(RES / "workflows_quality_summary.csv")
    rows = []
    for name in w.workflow:
        g = q[q.workflow == name].set_index("tool")
        e, p = g.loc["erp_pm"], g.loc["pm4py"]
        rows.append(f"{name.replace('%', chr(92) + '%')} & {e.fitness_mean:.3f} & {p.fitness_mean:.3f} & "
                    f"{e.precision_mean:.3f} & {p.precision_mean:.3f} \\\\")
    key["workflows_quality"] = q.to_dict(orient="records")
    return "\n".join(rows)


def tab_linking(key):
    c = pd.read_csv(RES / "linking_correctness.csv")
    c = c[c.on_missing == "drop"]
    rows = []
    for (pm, pa), g in c.groupby(["missing_rate", "reuse_rate"]):
        g = g.set_index("on_multiple")
        cells = [f"{100 * pm:.0f}\\%", f"{100 * pa:.0f}\\%", n(g.iloc[0].inv_missing_reported),
                 n(g.iloc[0].inv_ambiguous_reported)]
        for pol in ("drop", "first", "all"):
            r = g.loc[pol]
            cells.append(f"{r.inv_precision:.3f} / {r.inv_recall:.3f}")
        cells.append(f"{g.loc['first'].pay_precision:.3f} / {g.loc['first'].pay_recall:.3f}")
        rows.append(" & ".join(cells) + r" \\")
    full = pd.read_csv(RES / "linking_correctness.csv")
    key["linking_keep_equals_drop"] = bool(np.allclose(
        full[full.on_missing == "keep"].sort_values(["missing_rate", "reuse_rate", "on_multiple"])
        [["inv_precision", "inv_recall"]].to_numpy(),
        full[full.on_missing == "drop"].sort_values(["missing_rate", "reuse_rate", "on_multiple"])
        [["inv_precision", "inv_recall"]].to_numpy()))
    key["linking_correctness"] = full.to_dict(orient="records")
    return "\n".join(rows)


def tab_linking_scaling(key):
    s = pd.read_csv(RES / "linking_scaling.csv")
    fit = json.loads((RES / "linking_scaling_fit.json").read_text())
    rows = []
    for _, r in s.iterrows():
        rows.append(f"{n(r.po)} & {n(r.rows)} & {r.link_s:.3f} & {r.imperative_merge_s:.3f} & "
                    f"{r.link_s / r.imperative_merge_s:.1f} & {r.mapping_dfg_s:.2f} & "
                    f"{100 * r.link_s / r.mapping_dfg_s:.0f}\\% \\\\")
    key["linking_scaling"] = dict(fit=fit, rows=s.to_dict(orient="records"))
    return "\n".join(rows)


def tab_streaming(key):
    s = pd.read_csv(RES / "streaming.csv")
    rows, last = [], None
    for _, r in s.iterrows():
        if last is not None and r.late_share != last:
            rows.append(r"\midrule")
        last = r.late_share
        tool = ("ERP-PM, $\\Delta = " + f"{int(r.allowed_lateness_h)}$~h") if r.tool == "erp_pm_streaming" \
            else "pm4py streaming DFG"
        rows.append(" & ".join([
            f"{100 * r.late_share:.0f}\\%", tool, n(r.events_per_s), f"{r.latency_p50_us:.1f}",
            f"{r.latency_p99_us:.1f}", f"{r.traced_peak_mb:.1f}", n(r.peak_open_cases),
            n(r.dropped), f"{r.dfg_relative_error:.4f}",
        ]) + r" \\")
    key["streaming"] = s.to_dict(orient="records")
    return "\n".join(rows)


def tab_parallel(key):
    p = pd.read_csv(RES / "parallel.csv")
    rows, last = [], None
    for _, r in p.iterrows():
        if last is not None and r.dataset != last:
            rows.append(r"\midrule")
        last = r.dataset
        rows.append(" & ".join([
            r.dataset.replace("synthetic P2P, ", "P2P, ").replace(", three tables", "").replace("%", r"\%"),
            n(r.events), str(int(r.workers)), f"{r.total_s:.2f}",
            f"{r.link_s:.2f}", f"{r.partition_s:.2f}", f"{r.workers_s:.2f}", f"{r.merge_s:.3f}",
            f"{r.speedup:.2f}", f"{r.efficiency:.2f}", "yes" if r.same_graph_as_sequential else "no",
        ]) + r" \\")
    key["parallel"] = p.to_dict(orient="records")
    return "\n".join(rows)


TABLES = {"throughput": tab_throughput, "profiling": tab_profiling, "slopes": tab_slopes, "gc": tab_gc,
          "memory": tab_memory, "quality": tab_quality, "bpi_timing": tab_bpi_timing,
          "bpi_quality": tab_bpi_quality, "workflows": tab_workflows,
          "workflows_quality": tab_workflows_quality, "linking": tab_linking,
          "linking_scaling": tab_linking_scaling, "streaming": tab_streaming, "parallel": tab_parallel}


# ---------------------------------------------------------------- figures

def fig_scaling():
    per = pd.read_csv(RES / "timing_seeds_per_dataset.csv")
    fig, ax = plt.subplots(figsize=(5.4, 3.7), dpi=300)
    for tool in TOOLS:
        g = per[per.tool == tool].groupby("cases").agg(events=("events", "median"), med=("total_s", "median"),
                                                       lo=("total_s", "min"), hi=("total_s", "max"))
        ax.plot(g.events, g.med, marker="o", ms=3.5, lw=1.6, color=COLORS[tool], label=LABELS[tool])
        ax.fill_between(g.events, g.lo, g.hi, color=COLORS[tool], alpha=0.18, lw=0)
    erp = per[per.tool == "erp_pm"].groupby("cases").agg(events=("events", "median"), med=("total_s", "median"))
    x0, y0 = erp.events.iloc[3], erp.med.iloc[3]
    xs = np.geomspace(erp.events.iloc[3], erp.events.iloc[-1], 50)
    ax.plot(xs, y0 * (xs * np.log(xs)) / (x0 * np.log(x0)), ls="--", lw=1.0, color="#555555",
            label=r"$n \log n$ through ERP-PM at 40k events")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Events"); ax.set_ylabel("Time: event log + DFG (s)")
    ax.grid(True, which="major", color="#e4e3df", lw=0.6)
    ax.legend(frameon=False, fontsize=7)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_rq3_loglog.png")
    plt.close(fig)


def fig_parallel():
    p = pd.read_csv(RES / "parallel.csv")
    fig, ax = plt.subplots(figsize=(4.6, 3.3), dpi=300)
    for (name, g), c in zip(p.groupby("dataset", sort=False), ["#2a78d6", "#eb6834", "#1baf7a", "#8a5cc2"]):
        label = f"{name.replace('synthetic ', '').replace(', three tables', '')} ({g.events.iloc[0] / 1e6:.1f}M events)"
        ax.plot(g.workers, g.speedup, marker="o", ms=4, lw=1.5, color=c, label=label)
    ax.plot([1, 4], [1, 4], ls="--", lw=1, color="#555555", label="linear")
    ax.set_xticks([1, 2, 4]); ax.set_xlabel("Worker processes $P$"); ax.set_ylabel("Speed-up $t_1/t_P$")
    ax.grid(True, color="#e4e3df", lw=0.6)
    ax.legend(frameon=False, fontsize=6.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_parallel_speedup.png")
    plt.close(fig)


def inject(tables):
    tex = TEX.read_text()
    for name, body in tables.items():
        pat = re.compile(rf"(%<GEN {name}>\n).*?(%</GEN {name}>)", re.S)
        if not pat.search(tex):
            print(f"marker for table '{name}' not found; skipped")
            continue
        tex = pat.sub(lambda m: m.group(1) + body + "\n" + m.group(2), tex)
    TEX.write_text(tex)


def environment_line():
    env = json.loads((RES / "timing_seeds_environment.json").read_text())
    pk = env["packages"]
    return (f"{env['cpu_count']} cores of an {env['cpu_model']}, {env.get('memory_gb', '?')}~GB of memory, "
            f"Linux ({env['platform'].split('-')[1]}), Python {env['python']}, pandas {pk['pandas']}, "
            f"NumPy {pk['numpy']}, SciPy {pk['scipy']} and pm4py {pk['pm4py']}")


if __name__ == "__main__":
    key = {}
    tables = {}
    for name, fn in TABLES.items():
        try:
            tables[name] = fn(key)
        except FileNotFoundError as e:
            print(f"table '{name}' skipped: {e.filename} missing")
    inject(tables)
    try:
        key["environment"] = environment_line()
    except FileNotFoundError:
        pass
    for f in (fig_scaling, fig_parallel):
        try:
            f()
        except FileNotFoundError as e:
            print(f"{f.__name__} skipped: {e.filename} missing")
    (RES / "key_numbers.json").write_text(json.dumps(key, indent=1, default=float) + "\n")
    print(json.dumps({k: v for k, v in key.items() if not isinstance(v, list)}, indent=1, default=float)[:6000])
