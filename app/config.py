"""Project knobs in one place."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
GOLDEN_PATH = ROOT / "data" / "golden.json"
BASELINE_PATH = ROOT / "data" / "baseline.json"
RUNS_DIR = ROOT / "runs"

ANTHROPIC_MODEL = "claude-sonnet-4-6"

# Release gate: how far any metric may fall below the baseline before the
# candidate is blocked. 0.02 means a two-point drop on any per-field score
# (or on the all-fields-correct rate) fails the gate.
MAX_METRIC_DROP = 0.02

# How many per-document failures the report prints in full.
REPORT_MAX_FAILURES = 12
