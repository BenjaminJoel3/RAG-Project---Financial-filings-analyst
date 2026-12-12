"""Look up reported figures in the XBRL facts of the indexed 10-K filings.

Which filing a value comes from matters, because companies restate prior years. The rule
(decision 0005): when several years are asked for together, every year is taken from the
latest requested year's 10-K if that filing reports it, which is how the company presents
the comparison and how the golden set computes changes. A single year comes from its own
10-K. Only filings in the search index are used, so every figure can be cited to a filing
the assistant holds.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import psycopg

from filings_rag.tools.metrics import Metric

FULL_YEAR_MIN_DAYS = 340


@dataclass(frozen=True)
class Filing:
    ticker: str
    company_name: str
    fiscal_year: int
    accession_number: str
    source_url: str


@dataclass(frozen=True)
class FactValue:
    ticker: str
    company_name: str
    metric: str
    label: str
    fiscal_year: int
    value: float
    unit: str
    concept: str
    period_start: str | None
    period_end: str
    filing: Filing

    @property
    def citation_source(self) -> str:
        """Unique per value, so a citation maps back to exactly one fact."""
        return f"{self.filing.source_url}#xbrl={self.concept}:{self.period_end}"

    @property
    def title(self) -> str:
        return (
            f"{self.filing.company_name} 10-K FY{self.filing.fiscal_year}, Item 8 "
            f"(XBRL {self.concept})"
        )

    def as_text(self) -> str:
        if self.unit == "USD/shares":
            amount = f"${self.value:,.2f} per share"
        else:
            amount = f"${self.value:,.0f} (${self.value / 1e6:,.0f} million)"
        period = (
            f"as of {self.period_end}"
            if self.period_start is None
            else f"for the year {self.period_start} to {self.period_end}"
        )
        return (
            f"{self.company_name} {self.label}, fiscal year {self.fiscal_year}: {amount}, "
            f"{period}. Reported in the {self.filing.company_name} 10-K for fiscal year "
            f"{self.filing.fiscal_year} (accession {self.filing.accession_number}), "
            f"XBRL concept {self.concept}."
        )


def indexed_filings(conn: psycopg.Connection, ticker: str) -> dict[int, Filing]:
    rows = conn.execute(
        "SELECT DISTINCT ticker, company_name, fiscal_year, accession_number, source_url "
        "FROM chunks WHERE ticker = %s",
        [ticker],
    ).fetchall()
    return {row[2]: Filing(*row) for row in rows}


def _annual_values(
    conn: psycopg.Connection, filing: Filing, metric: Metric
) -> tuple[str, list[tuple]] | None:
    """(concept, rows newest first) for the first of the metric's concepts this filing uses."""
    for concept in metric.concepts:
        rows = conn.execute(
            "SELECT value, period_start, period_end FROM facts "
            "WHERE ticker = %s AND accession_number = %s AND concept = %s AND unit = %s "
            "ORDER BY period_end DESC",
            [filing.ticker, filing.accession_number, concept, metric.unit],
        ).fetchall()
        if metric.instant:
            rows = [r for r in rows if r[1] is None]
        else:
            rows = [
                r for r in rows if r[1] is not None and (r[2] - r[1]).days >= FULL_YEAR_MIN_DAYS
            ]
        by_end: dict[date, tuple] = {}
        for row in rows:
            by_end.setdefault(row[2], row)
        if by_end:
            return concept, [by_end[end] for end in sorted(by_end, reverse=True)]
    return None


def _value_in(
    conn: psycopg.Connection, filing: Filing, metric: Metric, year: int
) -> FactValue | None:
    found = _annual_values(conn, filing, metric)
    offset = filing.fiscal_year - year  # newest period is the filing's own fiscal year
    if not found or offset < 0 or offset >= len(found[1]):
        return None
    concept, rows = found
    value, start, end = rows[offset]
    return FactValue(
        ticker=filing.ticker,
        company_name=filing.company_name,
        metric=metric.key,
        label=metric.label,
        fiscal_year=year,
        value=float(value),
        unit=metric.unit,
        concept=concept,
        period_start=start.isoformat() if start else None,
        period_end=end.isoformat(),
        filing=filing,
    )


def get_facts(
    conn: psycopg.Connection, ticker: str, metric: Metric, fiscal_years: list[int]
) -> tuple[list[FactValue], list[int]]:
    """Values for each requested fiscal year, and the years no indexed filing reports."""
    filings = indexed_filings(conn, ticker)
    years = sorted(set(fiscal_years))
    if not years:
        return [], []
    latest = max(years)
    found: list[FactValue] = []
    missing: list[int] = []
    for year in years:
        # Preference: the latest requested year's 10-K (consistent comparisons), then the
        # year's own 10-K, then the earliest later 10-K that still reports the year.
        candidates = [latest, year] + sorted(y for y in filings if y > year)
        value = None
        for filing_year in dict.fromkeys(candidates):
            if filing_year in filings:
                value = _value_in(conn, filings[filing_year], metric, year)
                if value:
                    break
        if value:
            found.append(value)
        else:
            missing.append(year)
    return found, missing
