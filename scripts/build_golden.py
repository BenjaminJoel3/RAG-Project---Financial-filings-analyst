"""Generate numeric golden items (figure lookups and year-on-year changes) from XBRL facts.

Gold values come from the XBRL data each 10-K was filed with, so they are exactly what the
company reported. Every generated item starts with "reviewed": false; a person checks it
against the filing and sets it to true. Hand-written items (narrative, refusals) live in
evals/golden/dev_manual.jsonl and are merged in.

Usage:
    python scripts/build_golden.py           # writes evals/golden/dev.jsonl
"""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

CORPUS = Path("evals/corpus")
GOLDEN = Path("evals/golden")

NAMES = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "NVDA": "NVIDIA",
    "WMT": "Walmart",
    "GS": "Goldman Sachs",
    "HD": "Home Depot",
}

# metric -> (question wording, XBRL concepts in order of preference, unit)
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
    "eps_diluted": ("diluted earnings per share", ["EarningsPerShareDiluted"], "USD/shares"),
}
LOOKUP_METRICS = ("revenue", "net_income", "eps_diluted")
YOY_METRICS = ("revenue", "net_income")
YOY_TICKERS = ("AAPL", "MSFT", "NVDA", "WMT", "HD")
# Sections where reported figures appear: MD&A, financial statements, and Item 15 for
# filers (such as NVIDIA) that put their statements there.
FIGURE_ITEMS = ["7", "8", "15"]


def load_jsonl_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as fh:
        return [json.loads(line) for line in fh]


def filings() -> dict[tuple[str, int], str]:
    """(ticker, fiscal_year) -> accession number, from the corpus chunks."""
    out = {}
    for path in sorted((CORPUS / "chunks").glob("*.jsonl.gz")):
        with gzip.open(path, "rt") as fh:
            first = json.loads(fh.readline())
        out[(first["ticker"], first["fiscal_year"])] = first["accession_number"]
    return out


def annual_values(facts: list[dict], accession: str, concepts: list[str], unit: str) -> list[dict]:
    """Full-year values reported in one 10-K for the first concept it uses, newest first."""
    for concept in concepts:
        rows = [
            f
            for f in facts
            if f["accession_number"] == accession
            and f["concept"] == concept
            and f["unit"] == unit
            and f["period_start"]
            and (date.fromisoformat(f["period_end"]) - date.fromisoformat(f["period_start"])).days
            > 340
        ]
        if rows:
            by_end = {r["period_end"]: r for r in rows}
            return [by_end[end] for end in sorted(by_end, reverse=True)]
    return []


def write_keeping_reviews(path: Path, items: list[dict]) -> None:
    """Write items, keeping "reviewed": true for any item whose content has not changed.

    A person's review must survive a rebuild; an item whose question or gold answer changed
    needs reviewing again.
    """
    previous = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                item = json.loads(line)
                previous[item["id"]] = item

    def content(item: dict) -> dict:
        return {k: v for k, v in item.items() if k != "reviewed"}

    for item in items:
        old = previous.get(item["id"])
        if old and old.get("reviewed") and content(old) == content(item):
            item["reviewed"] = True
    path.write_text("".join(json.dumps(item) + "\n" for item in items))


def main() -> None:
    facts_by_ticker = {
        p.name.split(".")[0]: load_jsonl_gz(p) for p in (CORPUS / "facts").glob("*.jsonl.gz")
    }
    items: list[dict] = []
    counters: dict[str, int] = defaultdict(int)

    def add(category: str, **fields: object) -> None:
        counters[category] += 1
        items.append({"id": f"{category}-{counters[category]:03d}", "category": category, **fields})

    for (ticker, year), accession in sorted(filings().items()):
        name = NAMES[ticker]
        for metric in LOOKUP_METRICS:
            wording, concepts, unit = METRICS[metric]
            values = annual_values(facts_by_ticker[ticker], accession, concepts, unit)
            if not values:
                print(f"skip {ticker} FY{year} {metric}: no XBRL value")
                continue
            current = values[0]
            add(
                "figure_lookup",
                question=f"What was {name}'s {wording} for fiscal year {year}?",
                gold_value=current["value"],
                gold_unit=unit,
                gold_answer=(
                    f"{current['value']:,.2f} {unit} (XBRL {current['concept']}, "
                    f"period ending {current['period_end']})"
                ),
                gold_sources=[{"ticker": ticker, "fiscal_year": year, "items": FIGURE_ITEMS}],
                expect_refusal=False,
                reviewed=False,
            )
        if ticker in YOY_TICKERS and year == max(y for t, y in filings() if t == ticker):
            for metric in YOY_METRICS:
                wording, concepts, unit = METRICS[metric]
                values = annual_values(facts_by_ticker[ticker], accession, concepts, unit)
                if len(values) < 2:
                    continue
                current, prior = values[0], values[1]
                change = (current["value"] - prior["value"]) / abs(prior["value"]) * 100
                add(
                    "yoy_change",
                    question=(
                        f"By what percentage did {name}'s {wording} change from fiscal year "
                        f"{year - 1} to fiscal year {year}?"
                    ),
                    gold_value=round(change, 2),
                    gold_unit="percent",
                    gold_answer=(
                        f"{change:+.2f}% (from {prior['value']:,.0f} to {current['value']:,.0f} "
                        f"{unit}, XBRL {current['concept']})"
                    ),
                    gold_sources=[{"ticker": ticker, "fiscal_year": year, "items": FIGURE_ITEMS}],
                    expect_refusal=False,
                    reviewed=False,
                )

    manual = GOLDEN / "dev_manual.jsonl"
    if manual.exists():
        items += [json.loads(line) for line in manual.read_text().splitlines() if line.strip()]

    out = GOLDEN / "dev.jsonl"
    write_keeping_reviews(out, items)
    by_category: dict[str, int] = defaultdict(int)
    for item in items:
        by_category[item["category"]] += 1
    print(f"wrote {len(items)} items to {out}: {dict(by_category)}")


if __name__ == "__main__":
    main()
