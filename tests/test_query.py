import pytest

from filings_rag.query import companies, filters_for, fiscal_years
from filings_rag.retrieval import Filters


@pytest.mark.parametrize(
    "question, expected",
    [
        ("What was Apple's total revenue?", ("AAPL",)),
        ("How did NVIDIA's data center revenue grow?", ("NVDA",)),
        ("Compare JPMorgan and Goldman Sachs net income", ("JPM", "GS")),
        ("What does MSFT say about AI?", ("MSFT",)),
        ("What is The Home Depot's store count?", ("HD",)),
        ("Lowe's comparable sales", ("LOW",)),
    ],
)
def test_companies(question, expected):
    assert companies(question) == expected


def test_ambiguous_words_are_not_read_as_companies():
    # "target", "cost", "low" and "C" are ordinary words; only full names count.
    assert companies("What is the target cost at a low price? Item C.") == ()
    assert companies("What did Target Corporation report?") == ("TGT",)


@pytest.mark.parametrize(
    "question, expected",
    [
        ("revenue for fiscal year 2023", (2023,)),
        ("revenue in fiscal 2024", (2024,)),
        ("revenue in FY2024 and FY 2023", (2023, 2024)),
        ("revenue in FY24", (2024,)),
        ("change from fiscal year 2022 to fiscal year 2024", (2022, 2023, 2024)),
        ("between 2021 and 2023", (2021, 2022, 2023)),
        ("What are Apple's risk factors?", ()),
        ("revenue of 391,035 million", ()),
    ],
)
def test_fiscal_years(question, expected):
    assert fiscal_years(question) == expected


def test_filters_for_combines_both():
    assert filters_for("Apple's net income for fiscal year 2023?") == Filters(
        tickers=("AAPL",), fiscal_years=(2023,)
    )
