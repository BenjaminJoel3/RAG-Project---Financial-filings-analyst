import pytest

from filings_rag.evaluation.evidence import gold_inputs
from filings_rag.evaluation.failures import CAUSES, breakdown, classify

TABLE = "| Total net sales | 391,035 | 383,285 |"


def result(category="yoy_change", answer="", refused=False, expect_refusal=False, **extra):
    row = {
        "category": category,
        "answer": answer,
        "refused": refused,
        "expect_refusal": expect_refusal,
        "gold_value": 2.02,
        "gold_unit": "percent",
        "numeric_correct": False,
    }
    if category == "narrative":
        del row["numeric_correct"]
    return {**row, **extra}


INPUTS = [391_035e6, 383_285e6]


def cause(row, texts=(), facts=()):
    return classify(row, INPUTS, "USD", list(texts), list(facts))


def test_correct_answers_and_unanswered_rows_have_no_cause():
    assert cause(result(numeric_correct=True)) is None
    assert classify({"category": "refusal"}, [], "", [], []) is None
    assert cause(result(category="refusal", refused=True, expect_refusal=True)) is None


def test_refusal_causes():
    assert cause(result(expect_refusal=True)) == "missed_refusal"
    assert cause(result(refused=True)) == "wrong_refusal"


def test_figures_that_never_reached_the_model_are_a_retrieval_miss():
    assert cause(result(answer="It rose 5%.")) == "retrieval_miss"
    # Seen in a passage, or as XBRL facts, it is not.
    assert cause(result(answer="It rose 5%."), texts=[TABLE]) != "retrieval_miss"
    assert cause(result(answer="It rose 5%."), facts=INPUTS) != "retrieval_miss"


def test_right_inputs_wrong_result_is_a_calculation_error():
    row = result(answer="From $383,285 million to $391,035 million, up 3.1%.")
    assert cause(row, texts=[TABLE]) == "calculation_or_unit"


def test_a_figure_off_by_a_thousand_is_a_unit_error():
    row = result(category="figure_lookup", answer="Revenue was $391,035 thousand.")
    row["gold_value"], row["gold_unit"] = 391_035e6, "USD"
    assert classify(row, [391_035e6], "USD", [TABLE], []) == "calculation_or_unit"


def test_seen_but_answered_with_something_else_is_misread():
    row = result(answer="Revenue fell by 4%.")
    assert cause(row, texts=[TABLE]) == "misread_evidence"


def test_comparison_with_the_wrong_winner_is_wrong_even_if_the_number_matches():
    row = result(category="comparison", numeric_correct=True, key_point_recall=0.0)
    assert cause(row, texts=[TABLE]) is not None


@pytest.mark.parametrize(
    "extra, expected",
    [
        ({"judge": {"correct": False}, "first_relevant_rank": 2}, "misread_evidence"),
        ({"judge": {"correct": False}, "first_relevant_rank": None}, "retrieval_miss"),
        ({"judge": {"correct": True}, "first_relevant_rank": None}, None),
        ({"key_point_recall": 0.2, "first_relevant_rank": 1}, "misread_evidence"),
    ],
)
def test_narrative_items(extra, expected):
    assert cause(result(category="narrative", **extra)) == expected


def test_breakdown_lists_every_cause():
    counts = breakdown([{"failure_cause": "wrong_refusal"}, {"failure_cause": None}, {}])
    assert list(counts) == list(CAUSES) and counts["wrong_refusal"] == 1
    assert sum(counts.values()) == 1


def test_gold_inputs():
    assert gold_inputs({"inputs": [1, 2], "inputs_unit": "USD", "category": "ratio"}) == (
        [1.0, 2.0],
        "USD",
    )
    yoy = {
        "category": "yoy_change",
        "gold_answer": "+2.02% (from 383,285,000,000 to 391,035,000,000 USD, XBRL Revenues)",
    }
    assert gold_inputs(yoy) == ([391_035e6, 383_285e6], "USD")
    lookup = {"category": "figure_lookup", "gold_value": 6.13, "gold_unit": "USD/shares"}
    assert gold_inputs(lookup) == ([6.13], "USD/shares")
    assert gold_inputs({"category": "narrative"}) == ([], "")


def test_ambiguous_year_answers_must_state_the_assumption():
    row = result(category="ambiguous", numeric_correct=True, assumption_stated=False)
    assert cause(row, texts=[TABLE]) == "assumption_unstated"
    row["assumption_stated"] = True
    assert cause(row, texts=[TABLE]) is None
