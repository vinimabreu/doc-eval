"""Render an evaluation run for humans.

One render path: the run command and the report command both print the
same dict that evaluate() produced and the gate compares, so what you
read is exactly what gets gated.
"""

from . import config


def render(run: dict, max_failures: int | None = None) -> str:
    if max_failures is None:
        max_failures = config.REPORT_MAX_FAILURES
    lines = [
        f"extractor: {run['extractor']}    documents: {run['n_docs']}",
        f"documents with every field correct: {run['doc_perfect']}"
        f"/{run['n_docs']} ({run['doc_perfect_rate']:.3f})",
        "",
        f"{'field':<16}{'accuracy':>10}{'precision':>11}{'recall':>9}",
    ]
    for name, s in run["fields"].items():
        precision = _fmt(s.get("precision")) if s["nullable"] else "-"
        recall = _fmt(s.get("recall")) if s["nullable"] else "-"
        lines.append(f"{name:<16}{s['accuracy']:>10.3f}"
                     f"{precision:>11}{recall:>9}")
    lines += ["", "layout breakdown (share of field comparisons correct)"]
    for template, score in run["by_template"].items():
        bar = "#" * round(score * 30)
        lines.append(f"  {template:<12}{score:>7.3f}  {bar}")
    failures = run["failures"]
    if failures:
        lines += ["", f"failures ({min(max_failures, len(failures))} of "
                      f"{len(failures)} shown)"]
        for f in failures[:max_failures]:
            lines.append(f"  {f['doc']}  {f['template']:<11}{f['field']:<16}"
                         f"expected {f['expected']!r}, got {f['got']!r}")
    else:
        lines += ["", "no failures"]
    if run.get("errors"):
        lines += ["", f"extractor errors on {len(run['errors'])} document(s):"]
        for doc_id, err in run["errors"].items():
            lines.append(f"  {doc_id}: {err}")
    return "\n".join(lines)


def _fmt(value) -> str:
    return f"{value:.3f}" if value is not None else "n/a"
