# ERP-ProcessMiner: A toolkit for process mining on ERP event logs

[![PyPI version](https://badge.fury.io/py/erp-processminer.svg)](https://badge.fury.io/py/erp-processminer)
[![Tests](https://github.com/TerexSpace/erp-process-mining-tkit/actions/workflows/tests.yml/badge.svg)](https://github.com/TerexSpace/erp-process-mining-tkit/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

`ERP-ProcessMiner` transforms relational ERP exports into event logs and applies core process mining algorithms for discovery, conformance, and performance analysis. It is designed for researchers, educators, and practitioners who need a declarative, auditable way to bridge ERP schemas with process mining tooling.

## Key Features

- **ERP Data Transformation**: Map relational tables to event logs with flexible definitions for case IDs, activities, and timestamps.
- **Process Discovery**: Discover process models via Directly-Follows Graphs (DFG) and a simplified Heuristics Miner.
- **Conformance Checking**: Token-based replay to quantify deviations between a log and a Petri net.
- **Performance Analysis**: Cycle times, waiting times, and variant statistics for rapid diagnostics.
- **Visualization**: Graphviz-based DFG and Petri net renderings plus a lightweight HTML dashboard.

## Installation

```bash
pip install erp-processminer
# Optional: install Graphviz system binaries for visualization output
```

The Graphviz Python package is installed automatically, but you also need the Graphviz system executable in your `PATH` to render images. See the [Graphviz download page](https://graphviz.org/download/) for OS-specific instructions.

## Usage

### Python API

```python
import pandas as pd
from erp_processminer.io_erp import loaders, mappings
from erp_processminer.discovery import directly_follows
from erp_processminer.visualization import graphs

po_df = loaders.load_erp_data("purchase_orders.csv")
gr_df = loaders.load_erp_data("goods_receipts.csv")

config = {
    "case_id": "PO_NUMBER",
    "tables": {
        "purchase_orders": {"entity_id": "PO_NUMBER", "activity": "'Create PO'", "timestamp": "CREATION_DATE"},
        "goods_receipts": {"entity_id": "PO_NUMBER", "activity": "'Receive Goods'", "timestamp": "RECEIPT_DATE"},
    },
}

event_log = mappings.apply_mapping([po_df, gr_df], config)
dfg, start_acts, end_acts = directly_follows.discover_dfg(event_log)
graphs.visualize_dfg(dfg, start_acts, end_acts, output_file="dfg")
```

### Tables without the case key

A table that does not carry the case column can reach it through a table it
references. Here the invoice records only the goods receipt it settles:

```python
config = {
    "case_id": "PO_NUMBER",
    "tables": {
        "po":  {"entity_id": "PO_NUMBER", "activity": "'Create PO'", "timestamp": "PO_DATE"},
        "gr":  {"entity_id": "GR_NUMBER", "activity": "'Goods Receipt'", "timestamp": "GR_DATE"},
        "inv": {"entity_id": "INV_NUMBER", "activity": "'Record Invoice'", "timestamp": "INV_DATE",
                "link": {"table": "gr", "foreign_key": "GR_REF", "references": "GR_NUMBER",
                         "on_missing": "drop", "on_multiple": "error"}},
    },
}
report = {}
event_log = mappings.apply_mapping([po_df, gr_df, inv_df], config, report)
print(report["inv"])   # rows, linked_rows, missing_rows, ambiguous_rows, rows_dropped, ...
```

`on_missing` (`drop`, `keep`, `error`) decides what happens to a row whose
reference matches nothing; `on_multiple` (`error`, `drop`, `first`, `all`)
decides what happens when it matches more than one case. Links can be chained.
With `keep`, orphan rows become cases named `UNLINKED:<table>:<key>`; set
`"orphan_key"` in the link to a column, a list of columns (e.g.
`["BUKRS", "GJAHR", "BELNR"]`) or `"__row__"` when document numbers are reused.
Any table may set `"on_null_entity"` (`keep`, `drop`, `error`) for rows whose
`entity_id` is empty. See `src/erp_processminer/io_erp/linking.py` for the
exact rules.

### Multi-process DFG

```python
from erp_processminer.discovery.parallel import discover_dfg_partitioned

dfg, starts, ends = discover_dfg_partitioned([po_df, gr_df, inv_df], config, n_workers=4)
```

Cases are hashed into `n_workers` partitions after linking; each worker process
builds the event log and DFG of its partition and the parent adds them up. The
result equals the sequential `discover_dfg(apply_mapping_vectorized(...))`.

### Streaming DFG with late events

```python
from datetime import timedelta
from erp_processminer.discovery.streaming import StreamingDFG

stream = StreamingDFG(allowed_lateness=timedelta(hours=1),
                      end_activities={"Process Payment"},
                      idle_timeout=timedelta(days=30))
for case_id, activity, timestamp in events:      # in arrival order
    stream.add(case_id, activity, timestamp)
stream.edges            # directly-follows counts
stream.late_events_dropped, stream.open_cases
```

Late events within `allowed_lateness` are inserted in time order and the graph
is corrected; a case's state is deleted once it is closed and the watermark has
passed its last event. An in-order event costs O(1) plus O(log m) amortised for
the eviction heap (m open cases); a late event costs O(k) in the worst case for
a case with k buffered events. Identifiers of deleted cases are remembered for
`deleted_retention` (default: lateness + idle timeout), so memory stays bounded.

## Reproducing the experiments of the paper

```bash
python experiments/revision_r1.py all     # memory, quality, workflows, loc, bpi, bpi_scaling (and single-seed timing)
python experiments/revision_r2.py all     # multi-seed timing, gc, large memory, linking, streaming, parallel
python experiments/revision_tables.py     # tables and figures of the manuscript from the CSV results
python experiments/bpi2019_filter_stats.py BPI_Challenge_2019.xes   # BPI filtering funnel (needs the XES file)
```

Results are written to `experiments/results/revision1/`, each experiment with an
`<experiment>_environment.json` (git commit, machine, package versions).
Scripts and results of the originally submitted version are in
`experiments/legacy_v0/` and `experiments/results/legacy_v0/` (superseded).

### Command-line interface

```bash
# Transform ERP CSV files into an event log
erp-processminer erp-to-log mapping.json purchase_orders.csv goods_receipts.csv -o log.csv

# Discover a DFG and render it
erp-processminer discover log.csv --method dfg -o dfg.png
```

## Testing

Install test dependencies and run the suite:

```bash
pip install -e .[tests]
pytest
```

## Documentation

- Tutorials and guides live in `docs/` (see `docs/index.md` for an entry point).
- A worked example is available in `examples/erp_to_eventlog_p2p.py`.

## Citing

If you use the toolkit in academic work, please see `CITATION.cff` for citation information.

## Community Guidelines

We welcome contributions from the community! Here's how you can get involved:

### Contributing

- **Report bugs**: Open an issue in our [issue tracker](https://github.com/TerexSpace/erp-process-mining-tkit/issues) with a clear description and reproducible example
- **Suggest features**: Propose new features or enhancements through GitHub issues
- **Submit pull requests**: Fork the repository, make your changes, and submit a PR. Please ensure:
  - Your code follows the existing style and conventions
  - Tests are included for new functionality
  - Documentation is updated as needed
  - All tests pass before submission

For detailed contribution guidelines, see [CONTRIBUTING.md](CONTRIBUTING.md).

### Getting Support

- **Documentation**: Start with the tutorials in `docs/` and example code in `examples/`
- **Issues**: Search existing issues or create a new one for questions and problems
- **Discussions**: Use GitHub Discussions for general questions and community interaction

### Code of Conduct

This project adheres to a [Code of Conduct](CODE_OF_CONDUCT.md) that establishes expected behavior for all community members. We are committed to providing a welcoming and inclusive environment for everyone.

## License

MIT License (see `LICENSE`).
