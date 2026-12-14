import json
from pathlib import Path

import pytest

from filings_rag.evaluation.golden import (
    SealedSplitError,
    check_seal,
    file_sha256,
    load_items,
    split,
)
from filings_rag.evaluation.stats import bootstrap_ci, regression_threshold, spread


def test_bootstrap_interval_contains_the_mean_and_narrows_with_more_items():
    small = bootstrap_ci([1.0, 0.0] * 5)
    large = bootstrap_ci([1.0, 0.0] * 100)
    assert small[0] < 0.5 < small[1]
    assert (large[1] - large[0]) < (small[1] - small[0])
    assert bootstrap_ci([1.0]) is None
    assert bootstrap_ci([1.0] * 20) == (1.0, 1.0)


def test_spread_and_noise_aware_threshold():
    s = spread([0.90, 0.94, 0.92])
    assert s == {"mean": 0.92, "sd": 0.02, "min": 0.9, "max": 0.94}
    assert regression_threshold(0.02, s) == pytest.approx(0.04)
    assert regression_threshold(0.02, None) == 0.02
    assert regression_threshold(0.05, s) == 0.05


def items(category, n, prefix):
    return [{"id": f"{prefix}{i}", "category": category} for i in range(n)]


def test_split_is_stratified_deterministic_and_keeps_tuned_items_in_dev():
    rows = items("figure_lookup", 50, "f") + items("narrative", 40, "n") + items("refusal", 10, "r")
    tuned = {f"f{i}" for i in range(20)}
    dev, test = split(rows, 0.3, keep_in_dev=tuned)
    assert len(test) == 15 + 12 + 3
    assert not tuned & {r["id"] for r in test}
    assert {r["id"] for r in dev} | {r["id"] for r in test} == {r["id"] for r in rows}
    assert split(rows, 0.3, keep_in_dev=tuned) == (dev, test)


def test_split_takes_what_it_can_when_a_category_is_mostly_tuned():
    rows = items("yoy_change", 10, "y")
    dev, test = split(rows, 0.3, keep_in_dev={f"y{i}" for i in range(9)})
    assert [r["id"] for r in test] == ["y9"]


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_the_test_split_needs_final_and_an_intact_checksum(tmp_path):
    test = tmp_path / "test.jsonl"
    write(test, [{"id": "t1", "category": "narrative"}])
    (tmp_path / "test.sha256").write_text(f"{file_sha256(test)}  test.jsonl\n")
    dev = tmp_path / "dev.jsonl"
    write(dev, [{"id": "d1", "category": "narrative"}])

    assert [i["set"] for i in load_items([dev])] == ["dev"]
    with pytest.raises(SealedSplitError, match="--final"):
        load_items([dev, test])
    assert [i["id"] for i in load_items([dev, test], final=True)] == ["d1", "t1"]

    write(test, [{"id": "t1", "category": "narrative", "gold_answer": "peeked"}])
    with pytest.raises(SealedSplitError, match="edited"):
        check_seal(test)


def _run_eval_module():
    import importlib.util
    import sys

    path = Path(__file__).parents[1] / "scripts" / "run_eval.py"
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("run_eval", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row(item_id, golden_set):
    return {
        "id": item_id,
        "set": golden_set,
        "category": "figure_lookup",
        "gold_sources": [{"ticker": "AAPL", "fiscal_year": 2024, "items": ["8"]}],
        "recall@5": 1.0,
        "reciprocal_rank": 1.0,
    }


def test_test_split_is_its_own_overall_and_never_counted_as_dev():
    summarise = _run_eval_module().summarise
    alone = summarise([_row("t1", "test"), _row("t2", "test")], 5)
    assert alone["overall"]["items"] == 2
    assert "all_dev" not in alone and alone["sets"] == {}

    mixed = summarise([_row("d1", "dev"), _row("v1", "dev_v2"), _row("t1", "test")], 5)
    assert mixed["overall"]["items"] == 1
    assert mixed["all_dev"]["items"] == 2
