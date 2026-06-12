"""Command-line entry point.

    python main.py run --extractor rules            # key-free baseline run
    python main.py run --extractor claude           # needs ANTHROPIC_API_KEY
    python main.py gate runs/claude.json            # compare to the baseline
    python main.py report runs/rules.json           # re-render a saved run

run evaluates an extractor over the corpus, prints the report and saves
the run as JSON. gate compares a saved run against data/baseline.json and
exits 1 on regression, so it drops straight into CI. The whole test suite
is key-free: python -m pytest.
"""

import argparse
import json
import os
import sys

from app import config
from app.evaluate import evaluate
from app.extractors import LlmExtractor, RuleExtractor
from app.gate import run_gate
from app.gate import render as render_gate
from app.report import render


def load_golden() -> dict:
    return json.loads(config.GOLDEN_PATH.read_text(encoding="utf-8"))


def cmd_run(args) -> int:
    if args.extractor == "rules":
        extractor = RuleExtractor()
    else:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("error: set ANTHROPIC_API_KEY for the claude extractor "
                  "(the rules extractor and the tests run without it)",
                  file=sys.stderr)
            return 2
        from app.llm import ClaudeLLM
        extractor = LlmExtractor(ClaudeLLM())

    golden = load_golden()
    extractions = {}
    for doc_id in sorted(golden):
        text = (config.DOCS_DIR / f"{doc_id}.txt").read_text(encoding="utf-8")
        extractions[doc_id] = extractor.extract(doc_id, text)
        print(f"\rextracting {len(extractions)}/{len(golden)}",
              end="", file=sys.stderr)
    print(file=sys.stderr)

    run = evaluate(golden, extractions, extractor.name)
    print(render(run))

    out = args.out or (config.RUNS_DIR / f"{extractor.name}.json")
    config.RUNS_DIR.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(run, fh, indent=2)
    print(f"\nrun saved to {out}", file=sys.stderr)
    return 0


def cmd_gate(args) -> int:
    baseline = json.loads(open(args.baseline, encoding="utf-8").read())
    candidate = json.loads(open(args.candidate, encoding="utf-8").read())
    result = run_gate(baseline, candidate, args.max_drop)
    print(f"baseline:  {baseline['extractor']} "
          f"(perfect rate {baseline['doc_perfect_rate']:.3f})")
    print(f"candidate: {candidate['extractor']} "
          f"(perfect rate {candidate['doc_perfect_rate']:.3f})\n")
    print(render_gate(result))
    return 0 if result.passed else 1


def cmd_report(args) -> int:
    run = json.loads(open(args.run, encoding="utf-8").read())
    print(render(run, max_failures=args.failures))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="doc-eval")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="evaluate an extractor over the corpus")
    p_run.add_argument("--extractor", choices=["rules", "claude"],
                       default="rules")
    p_run.add_argument("--out", help="where to save the run JSON")
    p_run.set_defaults(fn=cmd_run)

    p_gate = sub.add_parser("gate", help="compare a run against the baseline")
    p_gate.add_argument("candidate", help="candidate run JSON")
    p_gate.add_argument("--baseline", default=str(config.BASELINE_PATH))
    p_gate.add_argument("--max-drop", type=float,
                        default=config.MAX_METRIC_DROP)
    p_gate.set_defaults(fn=cmd_gate)

    p_report = sub.add_parser("report", help="re-render a saved run")
    p_report.add_argument("run", help="run JSON to render")
    p_report.add_argument("--failures", type=int,
                          default=config.REPORT_MAX_FAILURES)
    p_report.set_defaults(fn=cmd_report)

    args = parser.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
