"""The partitioned, multi-process DFG equals the sequential one."""
import pandas as pd
import pytest

from erp_processminer.discovery.directly_follows import discover_dfg
from erp_processminer.discovery.parallel import discover_dfg_partitioned
from erp_processminer.io_erp.mappings import apply_mapping_vectorized

from test_linking import _config, _tables


def _single_table(n=300):
    rows = []
    for c in range(n):
        acts = ["A", "B", "C"] if c % 3 else ["A", "C", "B", "D"]
        for k, a in enumerate(acts):
            rows.append((f"c{c}", a, pd.Timestamp("2024-01-01") + pd.Timedelta(hours=c + k)))
    df = pd.DataFrame(rows, columns=["case_id", "activity", "timestamp"])
    cfg = {"case_id": "case_id", "tables": {"e": {"entity_id": "case_id", "activity": "activity",
                                                  "timestamp": "timestamp"}}}
    return [df], cfg


def _summary(result):
    dfg, starts, ends = result
    edges = {k: (d["frequency"], round(d["avg_duration"], 6)) for k, d in dfg.get_edges().items()}
    return edges, starts, ends


@pytest.mark.parametrize("workers", [1, 2, 3])
def test_partitioned_equals_sequential_single_table(workers):
    tables, cfg = _single_table()
    expected = _summary(discover_dfg(apply_mapping_vectorized(tables, cfg)))
    timings = {}
    assert _summary(discover_dfg_partitioned(tables, cfg, workers, timings=timings)) == expected
    assert set(timings) == {"link", "partition", "workers", "merge"}


def test_partitioned_equals_sequential_with_linking():
    tables, cfg = list(_tables()), _config()
    expected = _summary(discover_dfg(apply_mapping_vectorized(tables, cfg)))
    report = {}
    assert _summary(discover_dfg_partitioned(tables, cfg, 2, report=report)) == expected
    assert report["inv"]["missing_rows"] == 1
