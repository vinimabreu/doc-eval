"""The corpus is deterministic and the golden set is internally sound."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "data"))

import generate  # noqa: E402
from app import config  # noqa: E402
from app.normalize import normalize  # noqa: E402
from app.schema import BY_NAME, FIELD_NAMES  # noqa: E402


def read_corpus(tmp_path, name):
    out = tmp_path / name
    generate.main(out)
    golden = json.loads((out / "golden.json").read_text(encoding="utf-8"))
    docs = {p.name: p.read_text(encoding="utf-8")
            for p in (out / "docs").glob("*.txt")}
    return golden, docs


def test_same_seed_same_corpus_byte_for_byte(tmp_path):
    golden_a, docs_a = read_corpus(tmp_path, "a")
    golden_b, docs_b = read_corpus(tmp_path, "b")
    assert golden_a == golden_b
    assert docs_a == docs_b


def test_committed_corpus_matches_golden_ids():
    golden = json.loads(config.GOLDEN_PATH.read_text(encoding="utf-8"))
    files = {p.stem for p in config.DOCS_DIR.glob("*.txt")}
    assert len(golden) == 50
    assert set(golden) == files


def test_every_golden_value_is_already_canonical():
    # Golden values must survive normalization unchanged: if the golden set
    # itself needed cleaning, every score downstream would be suspect.
    golden = json.loads(config.GOLDEN_PATH.read_text(encoding="utf-8"))
    for entry in golden.values():
        for name in FIELD_NAMES:
            value = entry["fields"][name]
            kind = BY_NAME[name].kind
            if value is None:
                continue
            if kind in ("date", "money"):
                assert normalize(kind, value) == value


def test_all_five_layouts_present():
    golden = json.loads(config.GOLDEN_PATH.read_text(encoding="utf-8"))
    templates = {e["template"] for e in golden.values()}
    assert templates == {"acme", "nordwind", "brightside", "meridian",
                         "oneoff"}
