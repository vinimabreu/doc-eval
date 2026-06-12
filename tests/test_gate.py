"""The release gate blocks regressions and cannot be gamed."""

import copy

from app.gate import run_gate

BASELINE = {
    "extractor": "rules", "n_docs": 50,
    "doc_perfect_rate": 0.9,
    "fields": {
        "invoice_number": {"nullable": False, "accuracy": 0.96},
        "po_number": {"nullable": True, "accuracy": 0.98,
                      "precision": 1.0, "recall": 0.967},
    },
}


def candidate(**changes):
    cand = copy.deepcopy(BASELINE)
    cand["extractor"] = "claude"
    for path, value in changes.items():
        keys = path.split(".")
        target = cand
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
    return cand


def test_identical_runs_pass():
    result = run_gate(BASELINE, candidate())
    assert result.passed
    assert result.checked == 5      # perfect rate + 1 accuracy + acc/p/r


def test_field_accuracy_drop_fails_and_names_the_field():
    result = run_gate(BASELINE, candidate(**{"fields.invoice_number.accuracy": 0.90}))
    assert not result.passed
    assert any("invoice_number accuracy" in r for r in result.reasons)


def test_nullable_recall_drop_fails():
    result = run_gate(BASELINE, candidate(**{"fields.po_number.recall": 0.80}))
    assert not result.passed
    assert any("po_number recall" in r for r in result.reasons)


def test_drop_within_threshold_passes():
    result = run_gate(BASELINE, candidate(doc_perfect_rate=0.89),
                      max_drop=0.02)
    assert result.passed


def test_improvement_passes():
    result = run_gate(BASELINE, candidate(doc_perfect_rate=0.95))
    assert result.passed


def test_fewer_documents_fails():
    result = run_gate(BASELINE, candidate(n_docs=30))
    assert not result.passed
    assert any("30 documents" in r for r in result.reasons)


def test_missing_metric_fails_instead_of_being_skipped():
    cand = candidate()
    del cand["fields"]["po_number"]["recall"]
    result = run_gate(BASELINE, cand)
    assert not result.passed
    assert any("no value" in r for r in result.reasons)


def test_missing_field_fails():
    cand = candidate()
    del cand["fields"]["po_number"]
    result = run_gate(BASELINE, cand)
    assert not result.passed
    assert any("missing from the candidate" in r for r in result.reasons)
