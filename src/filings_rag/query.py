"""Read the company and fiscal year a question is about, to filter retrieval.

Analyst questions almost always name both ("Apple's revenue in fiscal 2024"). Searching
only that filing stops near-identical passages from other companies and years (every 10-K
has a "Total net revenue" line) from crowding out the right one. This is plain pattern
matching: cheap, deterministic and testable; a question that names neither is searched
across the whole corpus as before.
"""

from __future__ import annotations

import re

from filings_rag.retrieval import Filters

# Ticker -> names and short forms people use. Matched as whole words, case-insensitive,
# with an optional possessive ("Apple's").
COMPANY_ALIASES: dict[str, tuple[str, ...]] = {
    "AAPL": ("Apple",),
    "MSFT": ("Microsoft",),
    "GOOGL": ("Alphabet", "Google"),
    "AMZN": ("Amazon",),
    "NVDA": ("NVIDIA", "Nvidia"),
    "META": ("Meta Platforms", "Meta", "Facebook"),
    "ORCL": ("Oracle",),
    "JPM": ("JPMorgan Chase", "JPMorgan", "JP Morgan", "J.P. Morgan"),
    "BAC": ("Bank of America", "BofA"),
    "WFC": ("Wells Fargo",),
    "C": ("Citigroup", "Citi"),
    "GS": ("Goldman Sachs", "Goldman"),
    "MS": ("Morgan Stanley",),
    "WMT": ("Walmart", "Wal-Mart"),
    "COST": ("Costco",),
    "TGT": ("Target Corporation", "Target Corp"),
    "HD": ("Home Depot",),
    "LOW": ("Lowe's", "Lowes"),
    "KR": ("Kroger",),
    "DG": ("Dollar General",),
}

# Tickers too ambiguous to match as bare words ("C", "MS", "LOW", "COST" ...) are only
# matched in upper case and when they are not ordinary English words.
_SAFE_TICKERS = {"AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "ORCL", "JPM", "BAC", "WFC", "WMT"}

_YEAR = re.compile(
    r"\b(?:fiscal(?:\s+year)?\s*|FY\s*'?)?((?:19|20)\d{2})\b|\bFY\s*'?(\d{2})\b", re.IGNORECASE
)


def _alias_pattern(alias: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w.]){re.escape(alias)}(?:'s|’s|s')?(?!\w)", re.IGNORECASE)


_COMPANY_PATTERNS = [
    (ticker, _alias_pattern(alias))
    for ticker, aliases in COMPANY_ALIASES.items()
    for alias in aliases
]


def companies(question: str) -> tuple[str, ...]:
    found = [ticker for ticker, pattern in _COMPANY_PATTERNS if pattern.search(question)]
    found += [t for t in _SAFE_TICKERS if re.search(rf"\b{t}\b", question)]
    return tuple(dict.fromkeys(found))


def fiscal_years(question: str) -> tuple[int, ...]:
    years = []
    for full, short in _YEAR.findall(question):
        years.append(int(full) if full else 2000 + int(short))
    # "from 2022 to 2024" and "between 2022 and 2024" cover the years in between too.
    span = re.search(
        r"\b(?:from|between)\s+(?:fiscal(?:\s+year)?\s+|FY\s*)?(\d{4})\s+(?:to|and|through)\s+"
        r"(?:fiscal(?:\s+year)?\s+|FY\s*)?(\d{4})\b",
        question,
        re.IGNORECASE,
    )
    if span:
        start, end = sorted(int(y) for y in span.groups())
        years += range(start, end + 1)
    return tuple(sorted(set(years)))


def filters_for(question: str) -> Filters:
    return Filters(tickers=companies(question), fiscal_years=fiscal_years(question))
