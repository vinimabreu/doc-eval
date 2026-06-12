"""Full pipeline over the real committed corpus, still key-free."""

import json

from app import config
from app.evaluate import evaluate
from app.extractors import LlmExtractor, RuleExtractor
from app.gate import run_gate
from app.llm import ScriptedLLM


def load_golden():
    return json.loads(config.GOLDEN_PATH.read_text(encoding="utf-8"))


def run_rules():
    golden = load_golden()
    extractor = RuleExtractor()
    extractions = {
        doc_id: extractor.extract(
            doc_id,
            (config.DOCS_DIR / f"{doc_id}.txt").read_text(encoding="utf-8"))
        for doc_id in golden
    }
    return evaluate(golden, extractions, "rules")


def test_rules_baseline_holds_its_floor_on_the_real_corpus():
    result = run_rules()
    assert result["n_docs"] == 50
    assert result["doc_perfect_rate"] >= 0.8
    assert all(s["accuracy"] >= 0.9 for s in result["fields"].values())


def test_the_generalization_gap_is_visible():
    # The reason this project exists: per-field accuracy looks fine, but the
    # layout breakdown shows the rules collapsing on the layout family they
    # were not written against. If this ever stops being true, the corpus
    # has stopped doing its job.
    by_template = run_rules()["by_template"]
    for house in ("acme", "nordwind", "brightside", "meridian"):
        assert by_template["oneoff"] < by_template[house]


def test_committed_baseline_matches_a_fresh_rules_run():
    # data/baseline.json is what the gate trusts; it must be reproducible
    # from the committed corpus, not a hand-edited artifact.
    fresh = run_rules()
    baseline = json.loads(config.BASELINE_PATH.read_text(encoding="utf-8"))
    assert baseline["fields"] == fresh["fields"]
    assert baseline["doc_perfect_rate"] == fresh["doc_perfect_rate"]
    assert run_gate(baseline, fresh).passed


def test_scripted_llm_pipeline_end_to_end():
    golden = load_golden()
    doc_ids = sorted(golden)[:3]
    # Script a model that nails the first two documents and invents a PO
    # number on the third.
    responses = [dict(golden[d]["fields"]) for d in doc_ids]
    responses[2] = dict(responses[2]) | {"po_number": "PO-INVENTED"}
    extractor = LlmExtractor(ScriptedLLM(responses))
    extractions = {
        d: extractor.extract(
            d, (config.DOCS_DIR / f"{d}.txt").read_text(encoding="utf-8"))
        for d in doc_ids
    }
    small_golden = {d: golden[d] for d in doc_ids}
    result = evaluate(small_golden, extractions, "scripted")
    assert result["doc_perfect"] == 2
    po = result["fields"]["po_number"]
    assert po["fp"] == 1
