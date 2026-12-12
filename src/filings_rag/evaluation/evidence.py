"""Chunk-level evidence: which chunks actually state a gold figure.

Section-level retrieval scores (did we fetch *a* chunk from Item 7 or 8 of the right
filing?) overstate how often the answer model sees the number it needs: a 10-K's Item 8
has dozens of table chunks. Evidence chunks are the ones whose text contains the gold
figure as the filing prints it, so "evidence recall" measures what the answer step needs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# Filings print amounts in units, thousands or millions; tables say which in a header.
_SCALES = (1.0, 1e3, 1e6)


def printed_forms(value: float, unit: str) -> set[str]:
    """Ways a filing may print this value, e.g. 391035000000 USD -> '391,035' (millions)."""
    value = abs(value)
    if unit == "USD/shares":
        return {f"{value:.2f}"}
    forms = set()
    for scale in _SCALES:
        scaled = value / scale
        if scaled >= 100 and abs(scaled - round(scaled)) < 1e-6:
            forms.add(f"{round(scaled):,}")
    return forms


def _pattern(forms: Iterable[str]) -> re.Pattern[str] | None:
    forms = sorted(forms, key=len, reverse=True)
    if not forms:
        return None
    # Not part of a longer number: "391,035" must not match inside "1,391,035" or "391,0351".
    body = "|".join(re.escape(f) for f in forms)
    return re.compile(rf"(?<![\d,.])(?:{body})(?![\d]|[.,]\d)")


def states(text: str, value: float, unit: str) -> bool:
    pattern = _pattern(printed_forms(value, unit))
    return bool(pattern and pattern.search(text))


def evidence_chunks(chunks: Iterable[dict], values: list[float], unit: str) -> list[str]:
    """Ids of chunks stating every value; if none state them all, those stating the first."""
    chunks = list(chunks)
    all_values = [c["chunk_id"] for c in chunks if all(states(c["text"], v, unit) for v in values)]
    if all_values or len(values) == 1:
        return all_values
    return [c["chunk_id"] for c in chunks if states(c["text"], values[0], unit)]


def gold_inputs(item: dict) -> tuple[list[float], str]:
    """The reported figures an answer must read, and their unit.

    Items generated from stage 4 on list them as "inputs"; the original year-on-year items
    state them in the gold answer: "... (from 383,285,000,000 to 391,035,000,000 USD, ...)".
    """
    if item.get("inputs"):
        return [float(v) for v in item["inputs"]], item["inputs_unit"]
    if item["category"] == "figure_lookup":
        return [float(item["gold_value"])], item["gold_unit"]
    if item["category"] == "yoy_change":
        match = re.search(r"from (-?[\d,.]+) to (-?[\d,.]+) (\S+?),", item["gold_answer"])
        if match:
            prior, current, unit = match.groups()
            return [float(current.replace(",", "")), float(prior.replace(",", ""))], unit
    return [], ""


def first_evidence_rank(retrieved: list[str], evidence: Iterable[str]) -> int | None:
    wanted = set(evidence)
    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in wanted:
            return rank
    return None
