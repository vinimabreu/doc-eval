"""Scorer arithmetic, hand-computed on a three-document fixture."""

from app.evaluate import evaluate
from app.extractors import Extraction
from app.report import render


def fields(**overrides):
    base = {"invoice_number": "N-1", "invoice_date": "2026-05-01",
            "due_date": None, "vendor_name": "Vendor A", "po_number": None,
            "currency": "USD", "tax": None, "total": "100.00"}
    base.update(overrides)
    return base


GOLDEN = {
    "d1": {"template": "t1", "fields": fields()},
    "d2": {"template": "t1", "fields": fields(invoice_number="N-2",
                                              po_number="PO-9",
                                              tax="10.00")},
    "d3": {"template": "t2", "fields": fields(invoice_number="N-3",
                                              due_date="2026-06-01")},
}


def run(extractions):
    return evaluate(GOLDEN, extractions, "test")


def test_perfect_extractions_score_one_everywhere():
    extractions = {d: Extraction(d, dict(GOLDEN[d]["fields"]))
                   for d in GOLDEN}
    result = run(extractions)
    assert result["doc_perfect"] == 3
    assert result["doc_perfect_rate"] == 1.0
    assert all(s["accuracy"] == 1.0 for s in result["fields"].values())
    assert result["failures"] == []


def test_formatting_differences_are_not_errors():
    pretty = fields(invoice_date="May 1, 2026", total="$100.00",
                    currency="$", vendor_name="VENDOR  A")
    result = run({"d1": Extraction("d1", pretty),
                  "d2": Extraction("d2", dict(GOLDEN["d2"]["fields"])),
                  "d3": Extraction("d3", dict(GOLDEN["d3"]["fields"]))})
    assert result["doc_perfect"] == 3


def test_nullable_precision_and_recall_hand_computed():
    # po_number golden: d1 None, d2 PO-9, d3 None.
    # Extractor: d1 invents PO-X (fp), d2 misses (fn), d3 agrees None.
    extractions = {
        "d1": Extraction("d1", fields(po_number="PO-X")),
        "d2": Extraction("d2", dict(GOLDEN["d2"]["fields"]) | {"po_number": None}),
        "d3": Extraction("d3", dict(GOLDEN["d3"]["fields"])),
    }
    po = run(extractions)["fields"]["po_number"]
    assert (po["tp"], po["fp"], po["fn"]) == (0, 1, 1)
    assert po["precision"] == 0.0
    assert po["recall"] == 0.0
    assert po["accuracy"] == round(1 / 3, 4)       # only d3 is correct


def test_wrong_value_counts_as_both_fp_and_fn():
    extractions = {
        "d1": Extraction("d1", dict(GOLDEN["d1"]["fields"])),
        "d2": Extraction("d2", dict(GOLDEN["d2"]["fields"]) | {"tax": "11.00"}),
        "d3": Extraction("d3", dict(GOLDEN["d3"]["fields"])),
    }
    tax = run(extractions)["fields"]["tax"]
    assert (tax["tp"], tax["fp"], tax["fn"]) == (0, 1, 1)


def test_agreeing_on_null_counts_toward_accuracy():
    extractions = {d: Extraction(d, dict(GOLDEN[d]["fields"])) for d in GOLDEN}
    due = run(extractions)["fields"]["due_date"]
    assert due["accuracy"] == 1.0
    assert (due["tp"], due["fp"], due["fn"]) == (1, 0, 0)
    assert due["precision"] == 1.0 and due["recall"] == 1.0


def test_layout_breakdown_and_failures():
    bad = dict(GOLDEN["d3"]["fields"]) | {"total": "999.00"}
    extractions = {
        "d1": Extraction("d1", dict(GOLDEN["d1"]["fields"])),
        "d2": Extraction("d2", dict(GOLDEN["d2"]["fields"])),
        "d3": Extraction("d3", bad),
    }
    result = run(extractions)
    assert result["by_template"]["t1"] == 1.0
    assert result["by_template"]["t2"] == round(7 / 8, 4)
    assert result["doc_perfect"] == 2
    assert result["failures"] == [{"doc": "d3", "template": "t2",
                                   "field": "total",
                                   "expected": "100.00", "got": "999.00"}]


def test_missing_extraction_scores_required_fields_wrong():
    extractions = {
        "d1": Extraction("d1", dict(GOLDEN["d1"]["fields"])),
        "d2": Extraction("d2", dict(GOLDEN["d2"]["fields"])),
        # d3 never came back at all
    }
    result = run(extractions)
    assert result["doc_perfect"] == 2
    failed_fields = {f["field"] for f in result["failures"]}
    assert "invoice_number" in failed_fields
    assert "due_date" in failed_fields              # golden d3 has a due date


def test_report_renders_every_section():
    extractions = {d: Extraction(d, dict(GOLDEN[d]["fields"])) for d in GOLDEN}
    text = render(run(extractions))
    for needle in ["extractor: test", "invoice_number", "layout breakdown",
                   "no failures"]:
        assert needle in text
