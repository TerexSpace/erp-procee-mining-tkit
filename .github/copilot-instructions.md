# ERP-ProcessMiner Copilot Instructions

## Project Overview
A Python toolkit for transforming relational ERP exports into event logs and applying process mining algorithms (discovery, conformance, performance analysis). Targets researchers, educators, and practitioners bridging ERP schemas with process mining.

## Architecture

### Core Data Flow
```
ERP CSV/Tables → io_erp.loaders → pandas DataFrames → io_erp.mappings → EventLog → discovery/conformance → visualization
```

### Key Module Responsibilities
| Module | Purpose |
|--------|---------|
| `eventlog/structures.py` | Core immutable `Event`, mutable `Trace`, `EventLog` dataclasses |
| `eventlog/serialization.py` | CSV/DataFrame ↔ EventLog conversion (`dataframe_to_log`, `import_log_from_csv`) |
| `io_erp/mappings.py` | Transforms DataFrames to EventLog via declarative config dict |
| `discovery/directly_follows.py` | Discovers DFG with frequency + avg duration on edges |
| `discovery/heuristics_miner.py` | Builds Petri net from DFG using dependency thresholds |
| `conformance/token_replay.py` | Token-based replay for fitness calculation |
| `models/df_graph.py` | DFG wrapper around `networkx.DiGraph` |
| `models/petri_net.py` | `PetriNet`, `Place`, `Transition`, `Arc`, `Marking` structures |
| `visualization/graphs.py` | Graphviz-based rendering of DFG and Petri nets |
| `integration/pm4py_adapter.py` | Optional conversion to/from pm4py (requires pm4py install) |

## Mapping Configuration Pattern
The central pattern for ERP→EventLog transformation uses a config dict:
```python
config = {
    "case_id": "PO_NUMBER",  # Column linking all tables
    "tables": {
        "table_name": {
            "entity_id": "PO_NUMBER",
            "activity": "'Static Activity'",  # Quoted = literal, unquoted = column name
            "timestamp": "DATE_COLUMN"
        }
    }
}
event_log = mappings.apply_mapping([df1, df2], config)
```
**Critical**: DataFrames must be passed in the same order as `config['tables']` keys.

## Development Commands

```bash
# Install in editable mode with test deps
pip install -e .[tests]

# Run tests
pytest

# Run specific test file
pytest tests/test_eventlog_structures.py

# CLI usage
erp-processminer erp-to-log mapping.json data1.csv data2.csv -o log.csv
erp-processminer discover log.csv --method dfg -o model.png
erp-processminer discover log.csv --method heuristics -o petri_net.png
```

## Code Conventions

### Data Structures
- `Event` is **frozen** (immutable) dataclass with `case_id`, `activity`, `timestamp`, `attributes`
- `Trace` auto-sorts events by timestamp in `__post_init__`—pass unsorted events, they'll be ordered
- All timestamps must be `datetime` objects (use `pd.to_datetime()`)
- `DFG.finalize()` must be called after all edges are added to compute average durations

### Import Style
Use absolute imports within package:
```python
from erp_processminer.eventlog.structures import Event, Trace, EventLog
from erp_processminer.models.petri_net import PetriNet, Place, Transition
from erp_processminer.eventlog.serialization import dataframe_to_log, log_to_dataframe
```

### Test Pattern
Tests use pytest with no shared fixtures—each test creates its own data:
```python
def test_feature():
    e1 = Event(case_id="C-01", activity="A", timestamp=datetime(2023, 1, 1, 10, 0))
    trace = Trace(case_id="C-01", events=[e1])
    log = EventLog(traces=[trace])
    # Use dataframe_to_log() for quick test log creation from list data
```

For quick test logs, use `dataframe_to_log()`:
```python
log_df = pd.DataFrame([
    ['C-01', 'A', '2023-01-01 10:00:00'],
    ['C-01', 'B', '2023-01-01 11:00:00'],
], columns=['case_id', 'activity', 'timestamp'])
log = dataframe_to_log(log_df)
```

### Petri Net Pattern
When creating Petri nets, rebuild arc maps after adding arcs:
```python
net = PetriNet(name="example", places={p1, p2}, transitions={t1}, arcs={arc1})
# Arc lookup via net.in_arcs(node), net.out_arcs(node)
```

## External Dependencies
- `pandas`, `numpy`: Data handling
- `networkx`: Graph structures (DFG uses `nx.DiGraph`)
- `graphviz`: Visualization (requires system Graphviz binary in PATH)
- `pm4py`: Optional, only for `integration/pm4py_adapter.py`
- Python 3.11+ required

## Key Files for Reference
- `examples/erp_to_eventlog_p2p.py` - Complete P2P workflow example
- `tests/test_eventlog_structures.py` - Core data structure tests
- `tests/test_heuristics_miner.py` - Discovery algorithm test pattern
- `src/erp_processminer/cli.py` - CLI entry point structure
- `docs/tutorials/` - Jupyter notebook tutorials for P2P and O2C
