"""
Case-partitioned, multi-process construction of a directly-follows graph.

A directly-follows graph is a sum over cases: every edge, start and end count
comes from exactly one case. The graph of a log is therefore the sum of the
graphs of any partition of its cases, and the work can be split across
processes without changing the result.

Steps
-----
1. Resolve case identifiers for linked tables in the parent process
   (:func:`resolve_case_ids`), so that every row carries its case.
2. Assign each case to one of ``n_workers`` partitions by a hash of its
   identifier (64-bit pandas hash, so the assignment does not depend on the
   process or on Python's string-hash seed).
3. In each worker, build the event log of its partition with
   :func:`apply_mapping_vectorized` and discover its DFG.
4. Merge the partial graphs: frequencies, total durations, start, end and
   activity counts are added; average durations are recomputed.

On platforms with ``fork`` the partitions are inherited by the workers
copy-on-write; elsewhere they are pickled to the workers. Steps 1, 2 and 4 run
in the parent and bound the speed-up (Amdahl).
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import copy
import multiprocessing as mp
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from erp_processminer.discovery.directly_follows import discover_dfg
from erp_processminer.io_erp.linking import resolve_case_ids
from erp_processminer.io_erp.mappings import _resolve_df_map, apply_mapping_vectorized
from erp_processminer.models.df_graph import DFG

_PARTS: List[List[pd.DataFrame]] = []        # set in the parent before forking
_CONFIG: Dict[str, Any] = {}

PartialGraph = Tuple[Dict[Tuple[str, str], Tuple[float, float]], Counter, Counter, Counter]


def _unlinked_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """The configuration with link entries removed (case ids are already resolved)."""
    cfg = copy.deepcopy(config)
    for table in cfg["tables"].values():
        table.pop("link", None)
    return cfg


def _partial_graph(tables: List[pd.DataFrame], config: Dict[str, Any]) -> PartialGraph:
    log = apply_mapping_vectorized(tables, config)
    dfg, starts, ends = discover_dfg(log)
    edges = {k: (d["frequency"], d["total_duration"]) for k, d in dfg.get_edges().items()}
    return edges, Counter(starts), Counter(ends), Counter(dfg.activity_frequencies)


def _worker_forked(index: int) -> PartialGraph:
    return _partial_graph(_PARTS[index], _CONFIG)


def _worker_pickled(args) -> PartialGraph:
    tables, config = args
    return _partial_graph(tables, config)


def partition_by_case(
    df_map: Dict[str, pd.DataFrame], case_col: str, n_parts: int
) -> List[List[pd.DataFrame]]:
    """Split every table into *n_parts* by a stable hash of the case identifier."""
    parts: List[List[pd.DataFrame]] = [[] for _ in range(n_parts)]
    for df in df_map.values():
        bucket = (pd.util.hash_pandas_object(df[case_col].astype(str), index=False)
                  % n_parts).to_numpy()
        for p in range(n_parts):
            parts[p].append(df[bucket == p])
    return parts


def merge_partial_graphs(partials: List[PartialGraph]) -> Tuple[DFG, Dict[str, int], Dict[str, int]]:
    """Add partial graphs into one :class:`DFG`."""
    edges: Dict[Tuple[str, str], List[float]] = {}
    starts: Counter = Counter()
    ends: Counter = Counter()
    activities: Counter = Counter()
    for part_edges, s, e, a in partials:
        for key, (freq, dur) in part_edges.items():
            acc = edges.setdefault(key, [0, 0.0])
            acc[0] += freq
            acc[1] += dur
        starts.update(s)
        ends.update(e)
        activities.update(a)
    dfg = DFG()
    for activity, freq in activities.items():
        dfg.add_activity(activity)
        dfg.graph.nodes[activity]["frequency"] = freq
    for (u, v), (freq, dur) in edges.items():
        dfg.add_edge(u, v, weight=freq, duration=dur)
    dfg.finalize()
    dfg.start_activities = dict(starts)
    dfg.end_activities = dict(ends)
    dfg.activity_frequencies = dict(activities)
    return dfg, dict(starts), dict(ends)


def discover_dfg_partitioned(
    dataframes: List[pd.DataFrame],
    config: Dict[str, Any],
    n_workers: int,
    report: Optional[Dict[str, Any]] = None,
    timings: Optional[Dict[str, float]] = None,
) -> Tuple[DFG, Dict[str, int], Dict[str, int]]:
    """DFG of the mapped tables, built by *n_workers* processes on disjoint case partitions.

    The result equals ``discover_dfg(apply_mapping_vectorized(dataframes, config))``
    (edge frequencies, start and end activities exactly; durations up to
    floating-point summation order). If *timings* is given it receives the
    seconds spent in each phase: ``link``, ``partition``, ``workers``, ``merge``.
    """
    import time

    global _PARTS, _CONFIG
    t0 = time.perf_counter()
    df_map = resolve_case_ids(_resolve_df_map(dataframes, config), config, report)
    t1 = time.perf_counter()
    cfg = _unlinked_config(config)
    if n_workers <= 1:
        t2 = t1  # nothing to partition: the whole input is one partition
        partials = [_partial_graph(list(df_map.values()), cfg)]
        t3 = time.perf_counter()
    else:
        parts = partition_by_case(df_map, config["case_id"], n_workers)
        t2 = time.perf_counter()
        if "fork" in mp.get_all_start_methods():
            _PARTS, _CONFIG = parts, cfg
            try:
                with ProcessPoolExecutor(n_workers, mp_context=mp.get_context("fork")) as pool:
                    partials = list(pool.map(_worker_forked, range(n_workers)))
            finally:
                _PARTS, _CONFIG = [], {}
        else:  # pragma: no cover - Windows / macOS spawn
            with ProcessPoolExecutor(n_workers) as pool:
                partials = list(pool.map(_worker_pickled, [(p, cfg) for p in parts]))
        t3 = time.perf_counter()
    result = merge_partial_graphs(partials)
    t4 = time.perf_counter()
    if timings is not None:
        timings.update(link=t1 - t0, partition=t2 - t1, workers=t3 - t2, merge=t4 - t3)
    return result
