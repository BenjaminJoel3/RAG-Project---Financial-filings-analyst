"""Generate golden set v2 candidates from the frozen corpus.

Numeric items (figure lookups, year-on-year changes, margins, comparisons and
ambiguous-year questions) are generated from each 10-K's XBRL facts. Hand-written items
(narrative, out of scope, adversarial) live in evals/golden/v2_manual.jsonl and are merged
in. Nothing here repeats a question already in dev.jsonl or dev_extra.jsonl.

Every candidate starts "reviewed": false. After review (scripts/review_golden.py),
scripts/split_golden.py splits them into dev_v2.jsonl and the sealed test.jsonl.

Usage:
    python scripts/build_golden_v2.py      # writes evals/golden/v2_candidates.jsonl
"""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date
from pathlib import Path

from build_golden import write_keeping_reviews

from filings_rag.corpus import corpus_files, read_jsonl
from filings_rag.query import COMPANY_ALIASES
from filings_rag.tools.metrics import METRICS

CORPUS = Path("evals/corpus")
GOLDEN = Path("evals/golden")
SEED = 20261212
FIGURE_ITEMS = ["7", "8", "15"]

COUNTS = {"figure_lookup": 30, "yoy_change": 12, "ratio": 8, "comparison": 15, "ambiguous": 20}
LOOKUP_METRICS = (
    "revenue",
    "net_income",
    "eps_diluted",
    "operating_income",
    "operating_cash_flow",
    "total_assets",
)
WORDING = {
    "revenue": "total revenue",
    "net_income": "net income",
    "eps_diluted": "diluted earnings per share",
    "operating_income": "operating income",
    "operating_cash_flow": "net cash provided by operating activities",
    "total_assets": "total assets",
}


def name(ticker: str) -> str:
    return COMPANY_ALIASES[ticker][0]


# Shorter names for key points: an answer says "Target" or "Meta", not the full name.
KEY_NAME = {"TGT": "Target", "META": "Meta", "JPM": "JPMorgan", "GS": "Goldman"}


def owner(ticker: str) -> str:
    """Possessive company name: "Apple's", but "Lowe's", not "Lowe's's"."""
    company = name(ticker)
    return company if company.endswith("'s") else f"{company}'s"


def filings() -> dict[tuple[str, int], str]:
    out = {}
    for path in corpus_files(CORPUS / "chunks"):
        first = next(read_jsonl(path))
        out[(first["ticker"], first["fiscal_year"])] = first["accession_number"]
    return out


def values(facts: list[dict], accession: str, metric: str) -> list[dict]:
    """Values one 10-K reports for a metric, newest period first (first concept used)."""
    m = METRICS[metric]
    for concept in m.concepts:
        rows = [
            f
            for f in facts
            if f["accession_number"] == accession
            and f["concept"] == concept
            and f["unit"] == m.unit
        ]
        if m.instant:
            rows = [f for f in rows if not f["period_start"]]
        else:
            rows = [
                f
                for f in rows
                if f["period_start"]
                and (
                    date.fromisoformat(f["period_end"]) - date.fromisoformat(f["period_start"])
                ).days
                >= 340
            ]
        if rows:
            by_end = {r["period_end"]: r for r in rows}
            return [by_end[end] for end in sorted(by_end, reverse=True)]
    return []


def existing_questions() -> set[str]:
    out = set()
    for name_ in ("dev.jsonl", "dev_extra.jsonl"):
        path = GOLDEN / name_
        if path.exists():
            out |= {item["question"] for item in read_jsonl(path)}
    return out


def money(value: float, unit: str) -> str:
    return f"{value:,.2f} {unit}"


def main() -> None:
    rng = random.Random(SEED)
    facts = {p.name.split(".")[0]: list(read_jsonl(p)) for p in corpus_files(CORPUS / "facts")}
    accessions = filings()
    seen = existing_questions()
    by_category: dict[str, list[dict]] = defaultdict(list)

    def candidate(category: str, **fields: object) -> None:
        if fields["question"] not in seen:
            seen.add(str(fields["question"]))
            by_category[category].append(
                {"category": category, **fields, "expect_refusal": False, "reviewed": False}
            )

    def source(ticker: str, year: int) -> dict:
        return {"ticker": ticker, "fiscal_year": year, "items": FIGURE_ITEMS}

    keys = sorted(accessions)
    for ticker, year in keys:
        f = facts.get(ticker, [])
        acc = accessions[(ticker, year)]
        for metric in LOOKUP_METRICS:
            v = values(f, acc, metric)
            if not v:
                continue
            unit = METRICS[metric].unit
            when = "at the end of" if METRICS[metric].instant else "for"
            candidate(
                "figure_lookup",
                question=f"What was {owner(ticker)} {WORDING[metric]} {when} fiscal year {year}?",
                gold_value=v[0]["value"],
                gold_unit=unit,
                gold_answer=f"{money(v[0]['value'], unit)} (XBRL {v[0]['concept']}, period "
                f"ending {v[0]['period_end']})",
                gold_sources=[source(ticker, year)],
            )
            if len(v) >= 2 and not METRICS[metric].instant:
                change = (v[0]["value"] - v[1]["value"]) / abs(v[1]["value"]) * 100
                candidate(
                    "yoy_change",
                    question=f"By what percentage did {owner(ticker)} {WORDING[metric]} change "
                    f"from fiscal year {year - 1} to fiscal year {year}?",
                    gold_value=round(change, 2),
                    gold_unit="percent",
                    gold_answer=f"{change:+.2f}% (from {money(v[1]['value'], unit)} to "
                    f"{money(v[0]['value'], unit)}, XBRL {v[0]['concept']})",
                    inputs=[v[0]["value"], v[1]["value"]],
                    inputs_unit=unit,
                    gold_sources=[source(ticker, year)],
                )
        revenue = values(f, acc, "revenue")
        for metric, label in (
            ("net_income", "net margin"),
            ("operating_income", "operating margin"),
        ):
            v = values(f, acc, metric)
            if v and revenue:
                margin = v[0]["value"] / revenue[0]["value"] * 100
                candidate(
                    "ratio",
                    question=f"What was {owner(ticker)} {label} for fiscal year {year}?",
                    gold_value=round(margin, 2),
                    gold_unit="percent",
                    gold_answer=f"{margin:.2f}% ({WORDING[metric]} {v[0]['value']:,.0f} / total "
                    f"revenue {revenue[0]['value']:,.0f} USD)",
                    inputs=[v[0]["value"], revenue[0]["value"]],
                    inputs_unit="USD",
                    gold_sources=[source(ticker, year)],
                )
        # Ambiguous: a bare year for a company whose fiscal year does not end in December.
        if revenue and not revenue[0]["period_end"].endswith("-12-31"):
            candidate(
                "ambiguous",
                question=f"What was {owner(ticker)} total revenue in {year}?",
                gold_value=revenue[0]["value"],
                gold_unit="USD",
                gold_answer=f"Read as fiscal year {year}, which ended {revenue[0]['period_end']}: "
                f"{money(revenue[0]['value'], 'USD')}. The answer must say which fiscal year it "
                "used and when it ended.",
                gold_sources=[source(ticker, year)],
            )

    years = sorted({y for _, y in keys})
    for year in years:
        tickers = sorted({t for t, y in keys if y == year})
        pairs = [(a, b) for i, a in enumerate(tickers) for b in tickers[i + 1 :]]
        for a, b in rng.sample(pairs, min(len(pairs), 6)):
            metric = rng.choice(("revenue", "net_income", "operating_cash_flow"))
            va = values(facts.get(a, []), accessions[(a, year)], metric)
            vb = values(facts.get(b, []), accessions[(b, year)], metric)
            if not va or not vb:
                continue
            higher = a if va[0]["value"] >= vb[0]["value"] else b
            diff = abs(va[0]["value"] - vb[0]["value"])
            candidate(
                "comparison",
                question=f"Which reported higher {WORDING[metric]} for its fiscal year {year}, "
                f"{name(a)} or {name(b)}, and by how much?",
                gold_value=round(diff, 2),
                gold_unit="USD",
                gold_answer=f"{name(higher)}, by {money(diff, 'USD')} ({name(a)} "
                f"{va[0]['value']:,.2f}; {name(b)} {vb[0]['value']:,.2f}; each company's own "
                "fiscal year)",
                key_points=[KEY_NAME.get(higher, name(higher))],
                inputs=[va[0]["value"], vb[0]["value"]],
                inputs_unit="USD",
                gold_sources=[source(a, year), source(b, year)],
            )

    items: list[dict] = []
    for category, wanted in COUNTS.items():
        pool = by_category[category]
        chosen = rng.sample(pool, min(wanted, len(pool)))
        chosen.sort(key=lambda item: item["question"])
        for n, item in enumerate(chosen, start=1):
            items.append({"id": f"{category}-v{n:03d}", **item})
        print(f"{category}: {len(chosen)} of {len(pool)} candidates")

    manual = GOLDEN / "v2_manual.jsonl"
    if manual.exists():
        items += list(read_jsonl(manual))
    out = GOLDEN / "v2_candidates.jsonl"
    write_keeping_reviews(out, items)
    counts: dict[str, int] = defaultdict(int)
    for item in items:
        counts[item["category"]] += 1
    print(f"wrote {len(items)} items to {out}: {dict(counts)}")


if __name__ == "__main__":
    main()
