"""Analyst metric names mapped to the XBRL concepts companies tag them with.

Companies tag the same line item differently: Apple's revenue is
RevenueFromContractWithCustomerExcludingAssessedTax, Goldman Sachs reports
RevenuesNetOfInterestExpense, NVIDIA and Walmart use Revenues. Each metric lists its
concepts in order of preference; the first one a filing reports is used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    concepts: tuple[str, ...]
    unit: str  # "USD" or "USD/shares"
    instant: bool = False  # balance sheet value at year end, not a flow over the year


METRICS: dict[str, Metric] = {
    m.key: m
    for m in (
        Metric(
            "revenue",
            "Total revenue",
            (
                "Revenues",
                "RevenuesNetOfInterestExpense",
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "SalesRevenueNet",
            ),
            "USD",
        ),
        Metric(
            "cost_of_revenue",
            "Cost of revenue",
            ("CostOfRevenue", "CostOfGoodsAndServicesSold"),
            "USD",
        ),
        Metric("gross_profit", "Gross profit", ("GrossProfit",), "USD"),
        Metric("operating_income", "Operating income", ("OperatingIncomeLoss",), "USD"),
        Metric("net_income", "Net income", ("NetIncomeLoss",), "USD"),
        Metric(
            "eps_diluted", "Diluted earnings per share", ("EarningsPerShareDiluted",), "USD/shares"
        ),
        Metric("eps_basic", "Basic earnings per share", ("EarningsPerShareBasic",), "USD/shares"),
        Metric(
            "research_and_development",
            "Research and development expense",
            ("ResearchAndDevelopmentExpense",),
            "USD",
        ),
        Metric(
            "operating_cash_flow",
            "Net cash from operating activities",
            ("NetCashProvidedByUsedInOperatingActivities",),
            "USD",
        ),
        Metric(
            "capital_expenditures",
            "Capital expenditures (purchases of property and equipment)",
            ("PaymentsToAcquirePropertyPlantAndEquipment",),
            "USD",
        ),
        Metric("total_assets", "Total assets", ("Assets",), "USD", instant=True),
        Metric(
            "stockholders_equity",
            "Total stockholders' equity",
            ("StockholdersEquity",),
            "USD",
            instant=True,
        ),
        Metric(
            "long_term_debt",
            "Long-term debt, non-current",
            ("LongTermDebtNoncurrent",),
            "USD",
            instant=True,
        ),
    )
}

# Words analysts use, mapped to metric keys. Checked longest first.
ALIASES: dict[str, str] = {
    "revenue": "revenue",
    "revenues": "revenue",
    "net sales": "revenue",
    "total net sales": "revenue",
    "sales": "revenue",
    "net revenues": "revenue",
    "cost of sales": "cost_of_revenue",
    "cost of revenue": "cost_of_revenue",
    "gross profit": "gross_profit",
    "gross margin": "gross_profit",
    "operating income": "operating_income",
    "operating profit": "operating_income",
    "income from operations": "operating_income",
    "net income": "net_income",
    "net earnings": "net_income",
    "profit": "net_income",
    "diluted eps": "eps_diluted",
    "diluted earnings per share": "eps_diluted",
    "earnings per share": "eps_diluted",
    "eps": "eps_diluted",
    "basic eps": "eps_basic",
    "basic earnings per share": "eps_basic",
    "r&d": "research_and_development",
    "research and development": "research_and_development",
    "operating cash flow": "operating_cash_flow",
    "cash from operations": "operating_cash_flow",
    "capex": "capital_expenditures",
    "capital expenditures": "capital_expenditures",
    "total assets": "total_assets",
    "assets": "total_assets",
    "shareholders' equity": "stockholders_equity",
    "stockholders' equity": "stockholders_equity",
    "equity": "stockholders_equity",
    "long-term debt": "long_term_debt",
}


def resolve(name: str) -> Metric | None:
    """A metric from its key or an analyst's wording ('net sales', 'Diluted EPS')."""
    cleaned = re.sub(r"\s+", " ", name.strip().lower().replace("_", " "))
    key = cleaned.replace(" ", "_")
    if key in METRICS:
        return METRICS[key]
    if cleaned in ALIASES:
        return METRICS[ALIASES[cleaned]]
    for alias in sorted(ALIASES, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", cleaned):
            return METRICS[ALIASES[alias]]
    return None
