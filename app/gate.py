"""The release gate: may this candidate replace the baseline?

The question every prompt tweak, model upgrade and "small refactor" of an
extraction pipeline raises is the same: did anything get worse? Averages
hide that. A candidate can gain two points overall while silently losing
po_number recall, and nobody notices until a customer does.

So the gate compares metric by metric and fails loudly:

  * every field's accuracy, and precision/recall on nullable fields,
    may not drop more than MAX_METRIC_DROP below the baseline;
  * neither may the perfect-document rate;
  * a candidate that evaluated fewer documents than the baseline fails
    outright, because shrinking the eval set is the oldest trick in the
    book;
  * a metric the baseline has and the candidate lacks fails too: a gate
    that skips missing numbers can be passed by deleting them.

The exit code is the contract: 0 releases, 1 blocks. Wire it into CI and
a regression becomes a failed build instead of a production incident.
"""

from dataclasses import dataclass, field

from . import config


@dataclass
class GateResult:
    passed: bool = True
    reasons: list[str] = field(default_factory=list)
    checked: int = 0

    def fail(self, reason: str) -> None:
        self.passed = False
        self.reasons.append(reason)


def run_gate(baseline: dict, candidate: dict,
             max_drop: float = config.MAX_METRIC_DROP) -> GateResult:
    result = GateResult()

    if candidate["n_docs"] < baseline["n_docs"]:
        result.fail(f"candidate evaluated {candidate['n_docs']} documents, "
                    f"baseline evaluated {baseline['n_docs']}")

    _check(result, "doc_perfect_rate", baseline.get("doc_perfect_rate"),
           candidate.get("doc_perfect_rate"), max_drop)

    for name, base_stats in baseline["fields"].items():
        cand_stats = candidate["fields"].get(name)
        if cand_stats is None:
            result.fail(f"field '{name}' is missing from the candidate run")
            continue
        metrics = ["accuracy"]
        if base_stats.get("nullable"):
            metrics += ["precision", "recall"]
        for metric in metrics:
            _check(result, f"{name} {metric}", base_stats.get(metric),
                   cand_stats.get(metric), max_drop)

    return result


def _check(result: GateResult, label: str, base, cand, max_drop: float) -> None:
    if base is None:
        return                      # nothing to regress against
    if cand is None:
        result.fail(f"{label}: baseline has {base:.3f}, candidate has no value")
        return
    result.checked += 1
    if base - cand > max_drop:
        result.fail(f"{label} dropped {base:.3f} -> {cand:.3f} "
                    f"(max allowed drop {max_drop:.2f})")


def render(result: GateResult) -> str:
    lines = [f"checked {result.checked} metric(s) against the baseline"]
    if result.passed:
        lines.append("GATE PASSED: no metric regressed beyond the threshold")
    else:
        lines.append(f"GATE FAILED: {len(result.reasons)} regression(s)")
        lines += [f"  - {r}" for r in result.reasons]
    return "\n".join(lines)
