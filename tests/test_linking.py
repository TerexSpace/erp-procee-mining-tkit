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
