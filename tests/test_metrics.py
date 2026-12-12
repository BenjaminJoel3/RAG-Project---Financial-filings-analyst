import pytest

from filings_rag.tools.metrics import METRICS, resolve


@pytest.mark.parametrize(
    "name, key",
    [
        ("revenue", "revenue"),
        ("Net sales", "revenue"),
        ("total net sales", "revenue"),
        ("net_income", "net_income"),
        ("net earnings", "net_income"),
        ("Diluted EPS", "eps_diluted"),
        ("diluted earnings per share", "eps_diluted"),
        ("basic EPS", "eps_basic"),
        ("R&D", "research_and_development"),
        ("capex", "capital_expenditures"),
        ("operating_cash_flow", "operating_cash_flow"),
        ("total assets", "total_assets"),
        ("Total revenue for the year", "revenue"),
    ],
)
def test_resolve(name, key):
    assert resolve(name).key == key


def test_unknown_metric():
    assert resolve("number of stores") is None


def test_revenue_concepts_cover_how_each_company_tags_it():
    concepts = METRICS["revenue"].concepts
    # NVIDIA and Walmart, Goldman Sachs, Apple / Microsoft / Home Depot.
    assert {
        "Revenues",
        "RevenuesNetOfInterestExpense",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
    } <= set(concepts)
    assert concepts[0] == "Revenues"  # total revenues win over contract revenue alone


def test_balance_sheet_metrics_are_instants():
    assert METRICS["total_assets"].instant and not METRICS["revenue"].instant
