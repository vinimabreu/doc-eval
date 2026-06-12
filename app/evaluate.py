"""Score extractions against the golden set, field by field.

Scoring rules, written down so the numbers are auditable:

  * Both sides are normalized first (normalize.py); only canonical forms
    are compared, so formatting differences are never counted as errors.
  * Every field gets accuracy: correct comparisons over all documents.
    Two nulls agreeing on a nullable field count as correct, because
    knowing when a field is absent is part of the job.
  * Nullable fields additionally get precision and recall, treating
    "extractor produced a value" as the positive class:
      - true positive: golden has a value, extractor matched it;
      - false positive: extractor produced a value where golden has none,
        OR produced the wrong value;
      - false negative: golden has a value and the extractor missed it,
        OR produced the wrong value.
    A wrong value is both: it invented something and it missed the truth.
  * A document is perfect when every field is correct. The perfect-document
    rate is the headline number: per-field scores can all look high while
    most documents still carry at least one error.
  * Layout breakdown: share of correct field comparisons per layout
    family, which is where generalization gaps become visible.

The result is a plain JSON-ready dict, the same shape the report renders
and the release gate compares.
"""

from .extractors import Extraction
from .normalize import normalize
from .schema import FIELDS


def evaluate(golden: dict, extractions: dict[str, Extraction],
             extractor_name: str) -> dict:
    field_stats = {f.name: {"nullable": f.nullable, "correct": 0, "total": 0,
                            "tp": 0, "fp": 0, "fn": 0}
                   for f in FIELDS}
    by_template: dict[str, list[int]] = {}
    failures = []
    perfect = 0

    for doc_id, entry in sorted(golden.items()):
        template = entry["template"]
        extraction = extractions.get(doc_id) or Extraction(doc_id, {})
        doc_correct = True
        for f in FIELDS:
            expected = normalize(f.kind, entry["fields"].get(f.name))
            got = normalize(f.kind, extraction.fields.get(f.name))
            stats = field_stats[f.name]
            stats["total"] += 1
            correct = expected == got
            if correct:
                stats["correct"] += 1
            else:
                doc_correct = False
                failures.append({"doc": doc_id, "template": template,
                                 "field": f.name,
                                 "expected": expected, "got": got})
            if f.nullable:
                if got is not None and got == expected:
                    stats["tp"] += 1
                if got is not None and got != expected:
                    stats["fp"] += 1
                if expected is not None and got != expected:
                    stats["fn"] += 1
            by_template.setdefault(template, []).append(int(correct))
        if doc_correct:
            perfect += 1

    for stats in field_stats.values():
        stats["accuracy"] = round(stats["correct"] / stats["total"], 4)
        if stats["nullable"]:
            predicted = stats["tp"] + stats["fp"]
            actual = stats["tp"] + stats["fn"]
            stats["precision"] = round(stats["tp"] / predicted, 4) \
                if predicted else None
            stats["recall"] = round(stats["tp"] / actual, 4) if actual else None

    n_docs = len(golden)
    return {
        "extractor": extractor_name,
        "n_docs": n_docs,
        "doc_perfect": perfect,
        "doc_perfect_rate": round(perfect / n_docs, 4) if n_docs else 0.0,
        "fields": field_stats,
        "by_template": {t: round(sum(v) / len(v), 4)
                        for t, v in sorted(by_template.items())},
        "failures": failures,
        "errors": {e.doc_id: e.error for e in extractions.values() if e.error},
    }
