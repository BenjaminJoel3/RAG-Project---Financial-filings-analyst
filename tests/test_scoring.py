import pytest

from filings_rag.evaluation.scoring import (
    GoldSource,
    extract_numbers,
    first_relevant_rank,
    key_point_recall,
    numeric_match,
    recall_at_k,
    reciprocal_rank,
)

APPLE_FY24_REVENUE = 391_035_000_000


@pytest.mark.parametrize(
    "answer",
    [
        "Net sales were $391,035 million in fiscal 2024.",
        "Apple's revenue was $391.0 billion.",
        "Total net sales: 391,035,000,000 USD",
        "about $391 billion",
    ],
)
def test_amounts_match_across_units_and_rounding(answer):
    assert numeric_match(answer, APPLE_FY24_REVENUE)


@pytest.mark.parametrize(
    "answer",
    [
        "Net sales were $383,285 million in fiscal 2023.",  # prior year
        "Net sales were $391 million.",  # wrong unit
        "The filings provided do not contain this information.",
    ],
)
def test_wrong_or_missing_amounts_do_not_match(answer):
    assert not numeric_match(answer, APPLE_FY24_REVENUE)


def test_per_share_amounts():
    assert numeric_match("Diluted EPS was $6.08.", 6.08, per_share=True)
    assert not numeric_match("Diluted EPS was $6.11.", 6.08, per_share=True)


def test_percentages_match_within_a_tenth_of_a_point_and_only_as_percentages():
    assert numeric_match("Revenue grew 2.0% year over year.", 2.02, is_percent=True)
    assert numeric_match("Net income fell 3.4 percent.", -3.36, is_percent=True)
    assert not numeric_match("Revenue grew 2.5%.", 2.02, is_percent=True)
    assert not numeric_match("Revenue grew by 2.02 billion.", 2.02, is_percent=True)


def test_accounting_negatives_and_scales():
    values = [m.value for m in extract_numbers("Cost of sales (700) and $1.5bn and 12k")]
    assert values == [-700, 1.5e9, 12e3]


def test_year_words_are_not_read_as_scales():
    assert [m.value for m in extract_numbers("In 2024 the company grew.")] == [2024]


def test_ranking_metrics():
    gold = [GoldSource("AAPL", 2024, ("7", "8"))]
    retrieved = [("AAPL", 2023, "8"), ("MSFT", 2024, "8"), ("AAPL", 2024, "7")]
    rank = first_relevant_rank(retrieved, gold)
    assert rank == 3
    assert recall_at_k(rank, 5) == 1.0
    assert recall_at_k(rank, 2) == 0.0
    assert reciprocal_rank(rank) == pytest.approx(1 / 3)
    assert reciprocal_rank(None) == 0.0


def test_gold_source_without_items_matches_any_section():
    assert GoldSource("HD", 2024, ()).matches("HD", 2024, "1A")


def test_key_point_recall_is_case_insensitive():
    answer = "Segments: americas, Europe and Greater China."
    assert key_point_recall(answer, ["Americas", "Europe", "Japan"]) == pytest.approx(2 / 3)


def test_a_stated_table_unit_scales_bare_figures():
    assert numeric_match("Total net sales were 383,285 (in millions).", 383_285e6)
    assert numeric_match("In thousands: 4,368,000", 4_368e6)
    assert not numeric_match("Total net sales were 383,285.", 383_285e6)
    # A figure with its own unit word is not scaled again.
    assert not numeric_match("$383 billion (in millions elsewhere)", 383e15)


def test_fiscal_year_assumption_must_name_the_year_and_its_end():
    from filings_rag.evaluation.scoring import states_fiscal_assumption

    assert states_fiscal_assumption(
        "Taking 2024 as fiscal 2024, which ended September 28, 2024: $391,035 million."
    )
    assert states_fiscal_assumption("In fiscal year 2025 (ended 2025-01-31), revenue was ...")
    assert states_fiscal_assumption("For the year ended January 31, 2025 (fiscal 2025) ...")
    assert not states_fiscal_assumption("Revenue in 2024 was $391,035 million.")
    assert not states_fiscal_assumption("Fiscal 2024 revenue was $391,035 million.")
