# Simple P2P — 2 tables (PO header, Invoice)

## Imperative (pandas) implementation

```python
import pandas as pd
from pm4py.objects.log.util import dataframe_utils
from pm4py.objects.conversion.log import converter as log_converter

po_df = pd.read_csv('po.csv')
inv_df = pd.read_csv('invoice.csv')

po_events = pd.DataFrame({
    'case:concept:name': po_df['PO_NUMBER'].astype(str),
    'concept:name': 'Create PO',
    'time:timestamp': pd.to_datetime(po_df['CREATE_DATE']),
})

inv_events = pd.DataFrame({
    'case:concept:name': inv_df['PO_NUMBER'].astype(str),
    'concept:name': 'Record Invoice',
    'time:timestamp': pd.to_datetime(inv_df['INVOICE_DATE']),
})

combined = pd.concat([po_events, inv_events]).sort_values(
    ['case:concept:name', 'time:timestamp'])
combined = dataframe_utils.convert_timestamp_columns_in_df(combined)
log = log_converter.apply(combined)
```

## ERP-ProcessMiner: configuration (and the mapping call)

```python
config = {
    'case_id': 'PO_NUMBER',
    'tables': {
        'po':      {'entity_id': 'PO_NUMBER', 'activity': "'Create PO'",      'timestamp': 'CREATE_DATE'},
        'invoice': {'entity_id': 'PO_NUMBER', 'activity': "'Record Invoice'", 'timestamp': 'INVOICE_DATE'},
    }
}
log = apply_mapping([po_df, inv_df], config)
```

## ERP-ProcessMiner: Python code

```python
import pandas as pd
from erp_processminer.io_erp.mappings import apply_mapping

po_df = pd.read_csv('po.csv')
inv_df = pd.read_csv('invoice.csv')
```

Counting rule: non-blank lines that are not comments.
