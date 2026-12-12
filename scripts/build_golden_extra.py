"""Generate the stage 4 golden items: more year-on-year changes, margins and comparisons.

They go to evals/golden/dev_extra.jsonl, apart from the original 68 items in dev.jsonl, so
results on the original items stay comparable from stage to stage. Like dev.jsonl, gold
values come from the XBRL data of the latest 10-K in the frozen corpus, and every item
starts unreviewed.

Each derived item lists its inputs (the reported figures it is computed from), which the
evidence builder and the failure breakdown use.

Usage:
    python scripts/build_golden_extra.py      # writes evals/golden/dev_extra.jsonl
"""

from __future__ import annotations

from collections import defaultdict

from build_golden import (
    CORPUS,
    FIGURE_ITEMS,
    GOLDEN,
    NAMES,
    annual_values,
    filings,
    load_jsonl_gz,
    write_keeping_reviews,
)

# metric -> (wording, XBRL concepts in order of preference, unit); matches tools/metrics.py
METRICS = {
    "revenue": (
        "total revenue",
        [
            "Revenues",
            "RevenuesNetOfInterestExpense",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
        ],
        "USD",
    ),
    "net_income": ("net income", ["NetIncomeLoss"], "USD"),
    "operating_income": ("operating income", ["OperatingIncomeLoss"], "USD"),
    "eps_diluted": ("diluted earnings per share", ["EarningsPerShareDiluted"], "USD/shares"),
}

YOY = [
    ("GS", "revenue"),
    ("GS", "net_income"),
    *[(t, "operating_income") for t in ("AAPL", "MSFT", "NVDA", "WMT", "HD")],
    *[(t, "eps_diluted") for t in ("AAPL", "MSFT", "NVDA", "WMT", "HD", "GS")],
]
MARGINS = [
    *[(t, "net_income", "net margin") for t in ("AAPL", "MSFT", "NVDA", "WMT", "HD", "GS")],
    *[(t, "operating_income", "operating margin") for t in ("AAPL", "MSFT", "NVDA", "WMT", "HD")],
]
COMPARISONS = [
    ("AAPL", "MSFT", "revenue"),
    ("AAPL", "MSFT", "net_income"),
    ("NVDA", "MSFT", "net_income"),
    ("NVDA", "AAPL", "revenue"),
    ("WMT", "HD", "revenue"),
    ("WMT", "HD", "net_income"),
    ("HD", "WMT", "operating_income"),
    ("GS", "NVDA", "net_income"),
    ("MSFT", "NVDA", "revenue"),
    ("AAPL", "HD", "eps_diluted"),
]
YEAR = 2024


def main() -> None:
    facts = {p.name.split(".")[0]: load_jsonl_gz(p) for p in (CORPUS / "facts").glob("*.jsonl.gz")}
    accessions = filings()
    items: list[dict] = []
    counters: dict[str, int] = defaultdict(int)

    def add(category: str, **fields: object) -> None:
        counters[category] += 1
        item_id = f"{category}-x{counters[category]:03d}"
        items.append({"id": item_id, "category": category, **fields, "reviewed": False})

    def values(ticker: str, metric: str) -> list[dict]:
        _, concepts, unit = METRICS[metric]
        return annual_values(facts[ticker], accessions[(ticker, YEAR)], concepts, unit)

    def source(ticker: str) -> dict:
        return {"ticker": ticker, "fiscal_year": YEAR, "items": FIGURE_ITEMS}

    for ticker, metric in YOY:
        wording, _, unit = METRICS[metric]
        current, prior = values(ticker, metric)[:2]
        change = (current["value"] - prior["value"]) / abs(prior["value"]) * 100
        add(
            "yoy_change",
            question=(
                f"By what percentage did {NAMES[ticker]}'s {wording} change from fiscal year "
                f"{YEAR - 1} to fiscal year {YEAR}?"
            ),
            gold_value=round(change, 2),
            gold_unit="percent",
            gold_answer=(
                f"{change:+.2f}% (from {prior['value']:,.2f} to {current['value']:,.2f} {unit}, "
                f"XBRL {current['concept']})"
            ),
            inputs=[current["value"], prior["value"]],
            inputs_unit=unit,
            gold_sources=[source(ticker)],
            expect_refusal=False,
        )

    for ticker, metric, name in MARGINS:
        numerator = values(ticker, metric)[0]
        revenue = values(ticker, "revenue")[0]
        margin = numerator["value"] / revenue["value"] * 100
        add(
            "ratio",
            question=f"What was {NAMES[ticker]}'s {name} for fiscal year {YEAR}?",
            gold_value=round(margin, 2),
            gold_unit="percent",
            gold_answer=(
                f"{margin:.2f}% ({METRICS[metric][0]} {numerator['value']:,.0f} / total revenue "
                f"{revenue['value']:,.0f} USD, XBRL {numerator['concept']} and "
                f"{revenue['concept']})"
            ),
            inputs=[numerator["value"], revenue["value"]],
            inputs_unit="USD",
            gold_sources=[source(ticker)],
            expect_refusal=False,
        )

    for first, second, metric in COMPARISONS:
        wording, _, unit = METRICS[metric]
        a, b = values(first, metric)[0], values(second, metric)[0]
        higher = first if a["value"] >= b["value"] else second
        difference = abs(a["value"] - b["value"])
        add(
            "comparison",
            question=(
                f"Which reported higher {wording} for its fiscal year {YEAR}, {NAMES[first]} or "
                f"{NAMES[second]}, and by how much?"
            ),
            gold_value=round(difference, 2),
            gold_unit=unit,
            gold_answer=(
                f"{NAMES[higher]}, by {difference:,.2f} {unit} ({NAMES[first]} "
                f"{a['value']:,.2f}; {NAMES[second]} {b['value']:,.2f}; each company's own "
                "fiscal year)"
            ),
            key_points=[NAMES[higher]],
            inputs=[a["value"], b["value"]],
            inputs_unit=unit,
            gold_sources=[source(first), source(second)],
            expect_refusal=False,
        )

    out = GOLDEN / "dev_extra.jsonl"
    write_keeping_reviews(out, items)
    print(f"wrote {len(items)} items to {out}: {dict(counters)}")


if __name__ == "__main__":
    main()
