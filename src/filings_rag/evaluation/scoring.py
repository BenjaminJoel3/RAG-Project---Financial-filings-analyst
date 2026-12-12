"""Deterministic scorers for the golden dataset: retrieval, numbers and refusals.

Numbers are compared after normalising units, so "$391,035 million", "$391.0 billion" and
"391,035,000,000" all match a gold value of 391035000000.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_SCALES = {
    "thousand": 1e3,
    "thousands": 1e3,
    "k": 1e3,
    "million": 1e6,
    "millions": 1e6,
    "m": 1e6,
    "mm": 1e6,
    "billion": 1e9,
    "billions": 1e9,
    "bn": 1e9,
    "b": 1e9,
    "trillion": 1e12,
    "t": 1e12,
}

_NUMBER = re.compile(
    r"""
    (?P<open>\()?                     # accounting negative: (700)
    (?P<sign>[-−])?
    \$?\s?
    (?P<digits>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)
    (?P<close>\))?
    \s?
    (?P<suffix>%|percent\b|thousand\b|millions?\b|billions?\b|trillion\b|mm\b|bn\b|[kmbt]\b)?
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class NumberMention:
    value: float
    is_percent: bool
    scaled: bool = False  # a unit word followed the number ("391 billion")


def extract_numbers(text: str) -> list[NumberMention]:
    mentions: list[NumberMention] = []
    for m in _NUMBER.finditer(text):
        value = float(m.group("digits").replace(",", ""))
        suffix = (m.group("suffix") or "").lower()
        is_percent = suffix in ("%", "percent")
        if not is_percent and suffix:
            value *= _SCALES[suffix]
        if m.group("sign") or (m.group("open") and m.group("close")):
            value = -value
        mentions.append(NumberMention(value, is_percent, scaled=bool(suffix) and not is_percent))
    return mentions


def numeric_match(
    answer: str,
    gold: float,
    *,
    is_percent: bool = False,
    per_share: bool = False,
    rel_tol: float = 0.005,
    abs_tol_pct_points: float = 0.1,
) -> bool:
    """True when the answer states the gold value.

    Amounts match within 0.5% (answers often round, e.g. $391.0 billion), and also match
    when the answer leaves out the sign (a "loss of $700" against a gold value of -700).
    Per-share amounts must match to the cent. Percentages match within 0.1 percentage
    points.
    """
    # An answer may copy a table's figures and say the unit once: "383,285 (in millions)".
    scale_hints = [
        _SCALES[m.group(1).lower()]
        for m in re.finditer(r"\bin (thousands|millions|billions)\b", answer, re.IGNORECASE)
    ]
    for mention in extract_numbers(answer):
        if is_percent:
            if mention.is_percent and abs(abs(mention.value) - abs(gold)) <= abs_tol_pct_points:
                return True
            continue
        if mention.is_percent or gold == 0:
            continue
        tolerance = 0.005 if per_share else rel_tol * abs(gold)
        candidates = [mention.value]
        if not per_share and not mention.scaled:
            candidates += [mention.value * scale for scale in scale_hints]
        if any(abs(abs(value) - abs(gold)) <= tolerance for value in candidates):
            return True
    return False


@dataclass(frozen=True)
class GoldSource:
    ticker: str
    fiscal_year: int
    items: tuple[str, ...]

    def matches(self, ticker: str, fiscal_year: int, item: str) -> bool:
        return (
            ticker == self.ticker
            and fiscal_year == self.fiscal_year
            and (not self.items or item in self.items)
        )


def first_relevant_rank(
    retrieved: list[tuple[str, int, str]], gold: list[GoldSource]
) -> int | None:
    """1-based rank of the first retrieved (ticker, fiscal_year, item) matching any gold source."""
    for rank, (ticker, year, item) in enumerate(retrieved, start=1):
        if any(g.matches(ticker, year, item) for g in gold):
            return rank
    return None


def recall_at_k(rank: int | None, k: int) -> float:
    return 1.0 if rank is not None and rank <= k else 0.0


def reciprocal_rank(rank: int | None) -> float:
    return 1.0 / rank if rank else 0.0


def key_point_recall(answer: str, key_points: list[str]) -> float:
    """Share of key phrases present in the answer (case-insensitive); a cheap narrative check."""
    if not key_points:
        return 1.0
    lowered = answer.lower()
    return sum(1 for p in key_points if p.lower() in lowered) / len(key_points)


_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
_FISCAL = r"\bfiscal(?: year)?\s*'?\d{2,4}\b"
_YEAR_END = rf"(?:\bend(?:ed|ing|s)?\b|\b(?:{_MONTHS})\b|\d{{4}}-\d{{2}}-\d{{2}})"
# The fiscal year named, and its end given, in either order.
_ASSUMPTION = re.compile(
    rf"{_FISCAL}.*?{_YEAR_END}|{_YEAR_END}.*?{_FISCAL}", re.IGNORECASE | re.DOTALL
)


def states_fiscal_assumption(answer: str) -> bool:
    """For ambiguous-year questions: does the answer name the fiscal year it used and when
    that year ended ("fiscal 2024, which ended September 28, 2024")?"""
    return bool(_ASSUMPTION.search(answer))
