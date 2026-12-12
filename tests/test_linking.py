"""
Tests for case-id resolution through reference keys (invoice -> goods receipt -> PO).
"""

import pandas as pd
import pytest

from erp_processminer.io_erp.mappings import apply_mapping, apply_mapping_with_attributes


def _tables():
    po = pd.DataFrame({
        "PO_NUMBER": ["PO-1", "PO-2"],
        "PO_DATE": ["2024-01-01", "2024-01-02"],
    })
    gr = pd.DataFrame({
        "GR_NUMBER": ["GR-10", "GR-11", "GR-12"],
        "PO_NUMBER": ["PO-1", "PO-2", "PO-2"],
        "GR_DATE": ["2024-01-05", "2024-01-06", "2024-01-07"],
    })
    # INV-100 settles GR-10 (PO-1); INV-101 settles GR-11 (PO-2);
    # INV-102 references a goods receipt that does not exist.
    inv = pd.DataFrame({
        "INV_NUMBER": ["INV-100", "INV-101", "INV-102"],
        "GR_REF": ["GR-10", "GR-11", "GR-99"],
        "INV_DATE": ["2024-01-08", "2024-01-09", "2024-01-10"],
    })
    return po, gr, inv


def _config(on_missing="drop", on_multiple="error"):
    return {
        "case_id": "PO_NUMBER",
        "tables": {
            "po": {"entity_id": "PO_NUMBER", "activity": "'Create PO'", "timestamp": "PO_DATE"},
            "gr": {"entity_id": "GR_NUMBER", "activity": "'Goods Receipt'", "timestamp": "GR_DATE"},
            "inv": {
                "entity_id": "INV_NUMBER", "activity": "'Record Invoice'", "timestamp": "INV_DATE",
                "link": {"table": "gr", "foreign_key": "GR_REF", "references": "GR_NUMBER",
                         "on_missing": on_missing, "on_multiple": on_multiple},
            },
        },
    }


def _traces(log):
    return {t.case_id: [e.activity for e in t] for t in log}


def test_invoice_reaches_purchase_order_through_goods_receipt():
    report = {}
    log = apply_mapping(list(_tables()), _config(), report)
    assert _traces(log) == {
        "PO-1": ["Create PO", "Goods Receipt", "Record Invoice"],
        "PO-2": ["Create PO", "Goods Receipt", "Goods Receipt", "Record Invoice"],
    }
    assert report["inv"]["linked_rows"] == 2
    assert report["inv"]["missing_rows"] == 1
    assert report["inv"]["rows_dropped"] == 1
    assert report["inv"]["events"] == 2


def test_missing_reference_can_be_kept_as_its_own_case():
    log = apply_mapping(list(_tables()), _config(on_missing="keep"))
    traces = _traces(log)
    assert traces["UNLINKED:inv:INV-102"] == ["Record Invoice"]


def test_missing_reference_can_raise():
    with pytest.raises(ValueError, match="reference no record"):
        apply_mapping(list(_tables()), _config(on_missing="error"))


def _ambiguous_tables():
    po, gr, inv = _tables()
    # GR-10 now appears for two different purchase orders.
    gr = pd.concat([gr, pd.DataFrame({"GR_NUMBER": ["GR-10"], "PO_NUMBER": ["PO-2"],
                                      "GR_DATE": ["2024-01-04"]})], ignore_index=True)
    return po, gr, inv.iloc[:2]


def test_ambiguous_reference_raises_by_default():
    with pytest.raises(ValueError, match="more than one case"):
        apply_mapping(list(_ambiguous_tables()), _config())


def test_ambiguous_reference_rules():
    tables = list(_ambiguous_tables())
    dropped = _traces(apply_mapping(tables, _config(on_multiple="drop")))
    assert dropped["PO-1"] == ["Create PO", "Goods Receipt"]

    first = _traces(apply_mapping(tables, _config(on_multiple="first")))
    # The PO-2 receipt of GR-10 is earlier (2024-01-04), so the invoice goes there.
    assert first["PO-1"] == ["Create PO", "Goods Receipt"]
    assert first["PO-2"].count("Record Invoice") == 2

    report = {}
    every = _traces(apply_mapping(tables, _config(on_multiple="all"), report))
    assert every["PO-1"][-1] == "Record Invoice"
    assert every["PO-2"].count("Record Invoice") == 2
    assert report["inv"]["ambiguous_rows"] == 1 and report["inv"]["extra_events"] == 1


def test_matches_to_the_same_case_are_not_ambiguous():
    po, gr, inv = _tables()
    gr = pd.concat([gr, pd.DataFrame({"GR_NUMBER": ["GR-10"], "PO_NUMBER": ["PO-1"],
                                      "GR_DATE": ["2024-01-06"]})], ignore_index=True)
    report = {}
    apply_mapping([po, gr, inv.iloc[:2]], _config(), report)
    assert report["inv"]["ambiguous_rows"] == 0 and report["inv"]["events"] == 2


def test_attribute_path_uses_the_same_links():
    log = apply_mapping_with_attributes(list(_tables()), _config())
    assert _traces(log)["PO-1"] == ["Create PO", "Goods Receipt", "Record Invoice"]


def test_link_cycle_is_rejected():
    config = _config()
    config["tables"]["gr"]["link"] = {"table": "inv", "foreign_key": "X", "references": "INV_NUMBER"}
    po, gr, inv = _tables()
    gr = gr.drop(columns=["PO_NUMBER"]).assign(X="INV-100")
    with pytest.raises(ValueError, match="cycle"):
        apply_mapping([po, gr, inv], config)


# --------------------------------------------------------------- edge cases
def _orphan_config(orphan_key=None, on_null_entity=None):
    config = _config(on_missing="keep")
    if orphan_key is not None:
        config["tables"]["inv"]["link"]["orphan_key"] = orphan_key
    if on_null_entity is not None:
        config["tables"]["gr"]["on_null_entity"] = on_null_entity
    return config


def _orphan_tables():
    po, gr, _ = _tables()
    # Two unrelated orphan invoices reuse the number I-9 in different company
    # codes; a third has an empty reference.
    inv = pd.DataFrame({
        "INV_NUMBER": ["I-9", "I-9", "I-7"],
        "BUKRS": ["1000", "2000", "1000"],
        "GR_REF": ["GR-98", "GR-99", ""],
        "INV_DATE": ["2024-01-08", "2024-01-09", "2024-01-10"],
    })
    return po, gr, inv


def test_empty_reference_counts_as_missing():
    report = {}
    apply_mapping(list(_orphan_tables()), _orphan_config(), report)
    assert report["inv"]["missing_rows"] == 3
    assert report["inv"]["linked_rows"] == 0


def test_default_orphan_key_merges_rows_and_reports_it():
    report = {}
    log = apply_mapping(list(_orphan_tables()), _orphan_config(), report)
    traces = _traces(log)
    assert len(traces["UNLINKED:inv:I-9"]) == 2
    assert report["inv"]["orphan_cases"] == 2
    assert report["inv"]["orphan_rows_merged"] == 1


def test_composite_orphan_key_separates_reused_numbers():
    report = {}
    log = apply_mapping(list(_orphan_tables()),
                        _orphan_config(orphan_key=["BUKRS", "INV_NUMBER"]), report)
    traces = _traces(log)
    assert "UNLINKED:inv:1000|I-9" in traces and "UNLINKED:inv:2000|I-9" in traces
    assert report["inv"]["orphan_rows_merged"] == 0


def test_row_orphan_key_gives_every_row_its_own_case():
    report = {}
    log = apply_mapping(list(_orphan_tables()), _orphan_config(orphan_key="__row__"), report)
    orphans = [c for c in _traces(log) if c.startswith("UNLINKED:")]
    assert len(orphans) == 3
    assert report["inv"]["orphan_cases"] == 3


def test_missing_orphan_key_column_raises():
    with pytest.raises(ValueError, match="orphan_key"):
        apply_mapping(list(_orphan_tables()), _orphan_config(orphan_key="NOPE"))


def _null_gr_tables():
    po, gr, inv = _tables()
    gr = gr.copy()
    gr.loc[2, "GR_NUMBER"] = None          # goods receipt without a document number
    return po, gr, inv


def test_null_entity_key_is_kept_and_reported_by_default():
    report = {}
    log = apply_mapping(list(_null_gr_tables()), _orphan_config(), report)
    assert report["gr"]["null_entity_rows"] == 1
    assert _traces(log)["PO-2"].count("Goods Receipt") == 2


def test_null_entity_key_can_be_dropped():
    report = {}
    log = apply_mapping(list(_null_gr_tables()), _orphan_config(on_null_entity="drop"), report)
    assert _traces(log)["PO-2"].count("Goods Receipt") == 1


def test_null_entity_key_can_raise():
    with pytest.raises(ValueError, match="empty 'GR_NUMBER'"):
        apply_mapping(list(_null_gr_tables()), _orphan_config(on_null_entity="error"))
