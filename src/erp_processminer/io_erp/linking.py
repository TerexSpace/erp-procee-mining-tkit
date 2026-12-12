"""
Resolve case identifiers for ERP tables that do not carry the case key.

In many ERP exports only some tables hold the case key (for a purchase-to-pay
process, the purchase order number). Other tables refer to a related record
instead: an invoice may reference the goods receipt it settles, and only the
goods receipt carries the purchase order number. This module assigns each row
of such a table the case identifier of the record it references, following
chains of references (invoice -> goods receipt -> purchase order).

A table declares the reference in its mapping configuration::

    "invoice": {
        "entity_id": "INV_NUMBER",
        "activity": "'Record Invoice'",
        "timestamp": "INV_DATE",
        "link": {
            "table": "goods_receipt",     # table that is referenced
            "foreign_key": "GR_REF",      # column in this table
            "references": "GR_NUMBER",    # column in the referenced table
            "on_missing": "drop",         # drop | keep | error
            "on_multiple": "error",       # error | drop | first | all
            "orphan_key": "INV_NUMBER"    # optional, see 'keep' below
        }
    }

Any table may also declare ``"on_null_entity": "keep" | "drop" | "error"``
(default ``keep``) for rows whose ``entity_id`` is empty.

Rules
-----
* A row is **missing** when its foreign key is empty or matches no row of the
  referenced table.
    - ``drop`` (default): the row produces no event.
    - ``keep``: the row becomes an orphan case named
      ``UNLINKED:<table>:<orphan key values>``. The orphan key is a column or a
      list of columns (default: the table's ``entity_id``); missing rows that
      share all orphan-key values form one case, which is right for several
      rows of one document (line items) but wrong when an identifier is reused
      by unrelated documents (e.g. per company code or fiscal year). In that
      case give a composite key, e.g. ``["BUKRS", "GJAHR", "BELNR"]``, or
      ``"__row__"`` to make every missing row its own case. The report counts
      orphan cases built from more than one row (``orphan_rows_merged``) so
      that such merges are visible. Orphan rows with an empty orphan key are
      always given a per-row case identifier.
    - ``error``: raise ``ValueError``.
* A row is **ambiguous** when its foreign key matches referenced rows that
  belong to more than one case. Matches that resolve to the same case are not
  ambiguous.
    - ``error`` (default): raise ``ValueError``.
    - ``drop``: the row produces no event.
    - ``first``: use the case of the earliest referenced row (ties broken by
      case identifier).
    - ``all``: the row produces one event in every matching case; the event
      count therefore grows by the number of extra matches.

* A row has an **empty entity key** when its ``entity_id`` is null or the
  empty string. Such a row can still be a valid event of its case, but it
  cannot be referenced by another table.
    - ``keep`` (default): keep the row and count it in the report.
    - ``drop``: the row produces no event.
    - ``error``: raise ``ValueError``.

Every call fills an optional ``report`` dictionary with, per linked table, the
number of rows, linked rows, missing rows, ambiguous rows, rows dropped,
extra events created, orphan cases and merged orphan rows, and, for every table,
the number of rows with an empty entity key, so that the effect of each rule
can be audited.

The work per linked table is one hash join and one group-by on the key
columns: O(r + s) expected time for r rows and s referenced rows.
"""

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

MISSING_POLICIES = ("drop", "keep", "error")
MULTIPLE_POLICIES = ("error", "drop", "first", "all")
NULL_ENTITY_POLICIES = ("keep", "drop", "error")
ROW_KEY = "__row__"
_ROW = "__erp_pm_row__"


def _is_empty(values: pd.Series) -> pd.Series:
    """True where a key value is null or an empty / blank string."""
    return values.isna() | values.astype(str).str.strip().eq("")


def _handle_null_entities(
    name: str,
    df: pd.DataFrame,
    table_config: Dict[str, Any],
    report: Optional[Dict[str, Any]],
) -> pd.DataFrame:
    policy = table_config.get("on_null_entity", "keep")
    if policy not in NULL_ENTITY_POLICIES:
        raise ValueError(
            f"Table '{name}': on_null_entity must be one of {NULL_ENTITY_POLICIES}."
        )
    entity_col = table_config.get("entity_id")
    if not entity_col or entity_col not in df.columns:
        return df
    empty = _is_empty(df[entity_col])
    n_empty = int(empty.sum())
    if report is not None:
        entry = report.setdefault(name, {})
        entry["null_entity_rows"] = n_empty
        entry["on_null_entity"] = policy
    if n_empty and policy == "error":
        raise ValueError(
            f"Table '{name}': {n_empty} row(s) have an empty '{entity_col}' "
            "(on_null_entity='error')."
        )
    if n_empty and policy == "drop":
        return df[~empty.to_numpy()]
    return df


def _check_link(table_name: str, link: Dict[str, Any], tables: Dict[str, Any]) -> None:
    for key in ("table", "foreign_key", "references"):
        if not link.get(key):
            raise ValueError(f"Link of table '{table_name}' must define '{key}'.")
    if link["table"] not in tables:
        raise ValueError(
            f"Table '{table_name}' links to unknown table '{link['table']}'."
        )
    if link.get("on_missing", "drop") not in MISSING_POLICIES:
        raise ValueError(
            f"Table '{table_name}': on_missing must be one of {MISSING_POLICIES}."
        )
    if link.get("on_multiple", "error") not in MULTIPLE_POLICIES:
        raise ValueError(
            f"Table '{table_name}': on_multiple must be one of {MULTIPLE_POLICIES}."
        )


def resolve_case_ids(
    df_map: Dict[str, pd.DataFrame],
    config: Dict[str, Any],
    report: Optional[Dict[str, Any]] = None,
) -> Dict[str, pd.DataFrame]:
    """
    Return a copy of *df_map* in which every linked table has the case column.

    Tables without a ``link`` entry are returned unchanged and must already
    contain the case column. Linked tables must not contain it.
    """
    case_col = config["case_id"]
    tables = config["tables"]
    resolved: Dict[str, pd.DataFrame] = {}
    in_progress: set = set()

    def resolve(name: str) -> pd.DataFrame:
        if name in resolved:
            return resolved[name]
        if name in in_progress:
            raise ValueError(f"Link cycle detected involving table '{name}'.")
        in_progress.add(name)
        table_config = tables[name]
        df = _handle_null_entities(name, df_map[name], table_config, report)
        link = table_config.get("link")
        if link is None:
            resolved[name] = df
        else:
            if case_col in df.columns:
                raise ValueError(
                    f"Table '{name}' has a '{case_col}' column and a link; use one or the other."
                )
            _check_link(name, link, tables)
            target = resolve(link["table"])
            resolved[name] = _link_table(name, df, table_config, link, target,
                                         tables[link["table"]], case_col, report)
        in_progress.discard(name)
        return resolved[name]

    for table_name in tables:
        resolve(table_name)
    return resolved


def _link_table(
    name: str,
    df: pd.DataFrame,
    table_config: Dict[str, Any],
    link: Dict[str, Any],
    target: pd.DataFrame,
    target_config: Dict[str, Any],
    case_col: str,
    report: Optional[Dict[str, Any]],
) -> pd.DataFrame:
    fk, rk = link["foreign_key"], link["references"]
    on_missing = link.get("on_missing", "drop")
    on_multiple = link.get("on_multiple", "error")
    for column, frame, frame_name in ((fk, df, name), (rk, target, link["table"]),
                                      (case_col, target, link["table"])):
        if column not in frame.columns:
            raise ValueError(
                f"Linking '{name}' -> '{link['table']}': column '{column}' is missing "
                f"from '{frame_name}'. Available columns: {list(frame.columns)}"
            )

    # Distinct (key, case) pairs of the referenced table, with the earliest
    # timestamp of each pair for the 'first' rule.
    target_ts = pd.to_datetime(target[target_config["timestamp"]])
    lookup = (
        pd.DataFrame({"__key": target[rk], "__case": target[case_col].astype(str),
                      "__ts": target_ts})
        .loc[lambda f: ~_is_empty(f["__key"])]
        .groupby(["__key", "__case"], as_index=False, sort=False)["__ts"].min()
    )

    rows = df.reset_index(drop=True)
    keys = rows[fk].where(~_is_empty(rows[fk]))            # '' counts as missing
    left = pd.DataFrame({_ROW: range(len(rows)), "__key": keys})
    matched = left.merge(lookup, on="__key", how="left", sort=False)
    n_cases = matched.groupby(_ROW)["__case"].nunique()      # 0 = missing

    missing_rows = n_cases.index[n_cases == 0]
    ambiguous_rows = n_cases.index[n_cases > 1]

    if len(missing_rows) and on_missing == "error":
        raise ValueError(
            f"Table '{name}': {len(missing_rows)} row(s) reference no record in "
            f"'{link['table']}' (on_missing='error')."
        )
    if len(ambiguous_rows) and on_multiple == "error":
        raise ValueError(
            f"Table '{name}': {len(ambiguous_rows)} row(s) match more than one case "
            f"through '{link['table']}' (on_multiple='error')."
        )

    linked = matched.dropna(subset=["__case"])
    ambiguous = linked[_ROW].isin(ambiguous_rows)
    if on_multiple == "drop":
        linked = linked[~ambiguous]
    elif on_multiple == "first":
        linked = (linked.sort_values([_ROW, "__ts", "__case"], kind="mergesort")
                  .drop_duplicates(_ROW, keep="first"))
    # 'all' keeps every match.

    assignment = linked[[_ROW, "__case"]]
    orphan_cases = orphan_rows_merged = 0
    if on_missing == "keep" and len(missing_rows):
        orphan_ids = _orphan_ids(name, rows, missing_rows, table_config, link)
        orphan_cases = int(orphan_ids.nunique())
        orphan_rows_merged = int(len(orphan_ids) - orphan_cases)
        assignment = pd.concat([
            assignment,
            pd.DataFrame({_ROW: missing_rows, "__case": orphan_ids.to_numpy()}),
        ], ignore_index=True)

    assignment = assignment.sort_values([_ROW, "__case"], kind="mergesort")
    out = rows.iloc[assignment[_ROW].to_numpy()].reset_index(drop=True)
    out[case_col] = assignment["__case"].to_numpy()

    if report is not None:
        kept_rows = assignment[_ROW].nunique()
        entry = {
            "linked_through": link["table"],
            "rows": int(len(rows)),
            "linked_rows": int((n_cases == 1).sum()),
            "missing_rows": int(len(missing_rows)),
            "ambiguous_rows": int(len(ambiguous_rows)),
            "on_missing": on_missing,
            "on_multiple": on_multiple,
            "rows_dropped": int(len(rows) - kept_rows),
            "extra_events": int(len(assignment) - kept_rows),
            "events": int(len(assignment)),
            "orphan_cases": orphan_cases,
            "orphan_rows_merged": orphan_rows_merged,
        }
        report[name] = {**report.get(name, {}), **entry}
    return out


def _orphan_ids(
    name: str,
    rows: pd.DataFrame,
    missing_rows: pd.Index,
    table_config: Dict[str, Any],
    link: Dict[str, Any],
) -> pd.Series:
    """Case identifiers for missing rows kept under ``on_missing='keep'``."""
    key = link.get("orphan_key", table_config["entity_id"])
    per_row = pd.Series([f"UNLINKED:{name}:{ROW_KEY}{i}" for i in missing_rows],
                        index=missing_rows)
    if key == ROW_KEY:
        return per_row
    columns = [key] if isinstance(key, str) else list(key)
    absent = [c for c in columns if c not in rows.columns]
    if absent:
        raise ValueError(f"Table '{name}': orphan_key column(s) {absent} not found.")
    part = rows.loc[missing_rows, columns]
    empty = np.zeros(len(part), dtype=bool)
    for c in columns:
        empty |= _is_empty(part[c]).to_numpy()
    joined = part.astype(str).agg("|".join, axis=1)
    ids = f"UNLINKED:{name}:" + joined
    ids[empty] = per_row[empty]
    return ids
