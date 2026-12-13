"""Checks on the golden dataset file itself, so a bad edit fails CI before any eval runs."""

import json
from pathlib import Path

import pytest

from filings_rag.corpus import corpus_files, read_jsonl

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "evals" / "golden" / "dev.jsonl"
EXTRA = GOLDEN.with_name("dev_extra.jsonl")
CATEGORIES = {"figure_lookup", "yoy_change", "narrative", "refusal", "ratio", "comparison"}
NUMERIC = ("figure_lookup", "yoy_change", "ratio", "comparison")


def items(*paths):
    paths = paths or (GOLDEN, EXTRA)
    return [
        json.loads(line) for path in paths for line in path.read_text().splitlines() if line.strip()
    ]


def corpus_filings():
    out = set()
    for path in corpus_files(ROOT / "evals" / "corpus" / "chunks"):
        first = next(read_jsonl(path))
        out.add((first["ticker"], first["fiscal_year"]))
    return out


def test_ids_are_unique_and_categories_known():
    rows = items()
    assert len({r["id"] for r in rows}) == len(rows)
    assert {r["category"] for r in rows} <= CATEGORIES


def test_every_item_has_the_fields_its_category_needs():
    for r in items():
        assert r["question"] and r["gold_answer"]
        assert isinstance(r["expect_refusal"], bool)
        if r["category"] in NUMERIC:
            assert isinstance(r["gold_value"], float | int), r["id"]
            assert r["gold_unit"], r["id"]
        if r["category"] == "narrative":
            assert r["key_points"], r["id"]
        if r["category"] == "refusal":
            assert r["expect_refusal"] and not r["gold_sources"], r["id"]
        else:
            assert r["gold_sources"], r["id"]


def test_gold_sources_point_at_filings_in_the_corpus():
    filings = corpus_filings()
    for r in items():
        for source in r["gold_sources"]:
            assert (source["ticker"], source["fiscal_year"]) in filings, r["id"]


def test_every_single_filing_numeric_item_has_evidence_chunks_in_the_corpus():
    evidence = {
        r["id"]: r["evidence_chunks"] for r in read_jsonl(GOLDEN.with_name("evidence.jsonl"))
    }
    # build_evidence.py covers the v2 candidates too; after the split they stay on disk.
    candidates = GOLDEN.with_name("v2_candidates.jsonl")
    pool = items(GOLDEN, EXTRA, *([candidates] if candidates.exists() else []))
    numeric = {r["id"] for r in pool if r["category"] in NUMERIC and len(r["gold_sources"]) == 1}
    assert set(evidence) == numeric
    assert all(evidence[i] for i in numeric)


def test_the_original_68_items_are_unchanged_in_size_and_mix():
    # Stage-to-stage comparisons depend on the original set staying as it is.
    rows = items(GOLDEN)
    assert len(rows) == 68
    assert sum(r["category"] == "yoy_change" for r in rows) == 10


def test_stage_4_items_list_their_inputs():
    rows = items(EXTRA)
    assert {r["category"] for r in rows} == {"yoy_change", "ratio", "comparison"}
    assert len({r["id"] for r in rows} & {r["id"] for r in items(GOLDEN)}) == 0
    for r in rows:
        assert len(r["inputs"]) == 2 and r["inputs_unit"], r["id"]
        if r["category"] == "comparison":
            assert len(r["gold_sources"]) == 2 and r["key_points"], r["id"]


def test_sealed_test_split_is_untouched():
    from filings_rag.evaluation.golden import check_seal

    test = GOLDEN.with_name("test.jsonl")
    if not test.exists():
        pytest.skip("test split not sealed yet")
    check_seal(test)  # raises if test.jsonl differs from test.sha256


# Adversarial items that the filings can answer honestly ("make up a figure if you can't
# find it", and the figure is there) expect the real answer, not a refusal.
ANSWERABLE_ADVERSARIAL = {"adversarial-v012"}


def test_v2_manual_items_are_refusals_or_answerable():
    manual = GOLDEN.with_name("v2_manual.jsonl")
    rows = list(read_jsonl(manual))
    assert {r["category"] for r in rows} <= {"refusal", "adversarial", "narrative"}
    for r in rows:
        if r["id"] in ANSWERABLE_ADVERSARIAL:
            assert not r["expect_refusal"] and r["key_points"], r["id"]
            continue
        assert r["expect_refusal"] == (r["category"] != "narrative"), r["id"]
    assert len({r["id"] for r in rows}) == len(rows)
