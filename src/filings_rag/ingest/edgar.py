"""Client for SEC EDGAR: company lookup, 10-K filing lists, documents and XBRL facts.

Follows the SEC fair access policy (https://www.sec.gov/os/accessing-edgar-data):
every request declares a User-Agent, requests are rate limited below 10 per second,
and every response is cached on disk so each file is downloaded once.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx

SEC_WWW = "https://www.sec.gov"
SEC_DATA = "https://data.sec.gov"

log = logging.getLogger(__name__)
TICKERS_URL = f"{SEC_WWW}/files/company_tickers.json"


class EdgarError(RuntimeError):
    """Raised when EDGAR returns something we cannot use."""


@dataclass(frozen=True)
class Company:
    cik: int
    ticker: str
    name: str

    @property
    def cik10(self) -> str:
        """CIK zero-padded to 10 digits, as data.sec.gov URLs expect."""
        return f"{self.cik:010d}"


@dataclass(frozen=True)
class Filing:
    company: Company
    form: str
    accession_number: str
    filing_date: date
    report_date: date
    primary_document: str
    fiscal_year_label: int | None = None

    @property
    def fiscal_year(self) -> int:
        """The fiscal year as the company names it.

        Taken from the filing's XBRL data (DocumentFiscalYearFocus) when known, because
        conventions differ: Walmart calls the year ended January 2025 "fiscal 2025", but
        Home Depot calls the year ended February 2025 "fiscal 2024". Without XBRL data,
        falls back to the calendar year in which the reporting period ends.
        """
        if self.fiscal_year_label is not None:
            return self.fiscal_year_label
        return self.report_date.year

    @property
    def url(self) -> str:
        accession = self.accession_number.replace("-", "")
        return (
            f"{SEC_WWW}/Archives/edgar/data/{self.company.cik}/{accession}/{self.primary_document}"
        )


@dataclass(frozen=True)
class Fact:
    """One reported XBRL value, e.g. Revenues for the year ended 2024-09-28."""

    ticker: str
    taxonomy: str
    concept: str
    unit: str
    value: float
    period_start: date | None
    period_end: date
    fiscal_year: int | None
    fiscal_period: str | None
    form: str
    accession_number: str
    frame: str | None


class RateLimiter:
    """Allows at most `per_second` calls per second by spacing them evenly."""

    def __init__(
        self,
        per_second: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 0 < per_second <= 10:
            raise ValueError("SEC fair access allows at most 10 requests per second")
        self._interval = 1.0 / per_second
        self._clock = clock
        self._sleep = sleep
        self._next_allowed = 0.0

    def wait(self) -> None:
        now = self._clock()
        if now < self._next_allowed:
            self._sleep(self._next_allowed - now)
            now = self._next_allowed
        self._next_allowed = now + self._interval


class EdgarClient:
    def __init__(
        self,
        user_agent: str,
        cache_dir: Path,
        requests_per_second: float = 8.0,
        transport: httpx.BaseTransport | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        if "@" not in user_agent:
            raise ValueError("SEC requires a User-Agent that includes a contact email")
        self._http = httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"},
            timeout=30.0,
            follow_redirects=True,
            transport=transport,
        )
        self._cache_dir = cache_dir
        self._limiter = rate_limiter or RateLimiter(requests_per_second)
        self._tickers: dict[str, Company] | None = None

    # ------------------------------------------------------------------ http + cache

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode()).hexdigest()[:16]
        name = url.rstrip("/").rsplit("/", 1)[-1][:80]
        return self._cache_dir / f"{digest}-{name}"

    def get_bytes(self, url: str) -> bytes:
        path = self._cache_path(url)
        if path.exists():
            return path.read_bytes()
        self._limiter.wait()
        response = self._http.get(url)
        if response.status_code != 200:
            raise EdgarError(f"GET {url} returned HTTP {response.status_code}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        return response.content

    def get_json(self, url: str) -> Any:
        return json.loads(self.get_bytes(url))

    # ------------------------------------------------------------------ companies

    def company(self, ticker: str) -> Company:
        if self._tickers is None:
            rows = self.get_json(TICKERS_URL).values()
            self._tickers = {
                row["ticker"].upper(): Company(
                    int(row["cik_str"]), row["ticker"].upper(), row["title"]
                )
                for row in rows
            }
        try:
            return self._tickers[ticker.upper()]
        except KeyError as exc:
            raise EdgarError(f"Unknown ticker {ticker!r}") from exc

    # ------------------------------------------------------------------ filings

    def _submission_pages(self, company: Company) -> Iterator[dict[str, list[Any]]]:
        """Yields the column-oriented filing tables: the recent page, then older pages."""
        root = self.get_json(f"{SEC_DATA}/submissions/CIK{company.cik10}.json")
        yield root["filings"]["recent"]
        for extra in root["filings"].get("files", []):
            yield self.get_json(f"{SEC_DATA}/submissions/{extra['name']}")

    def list_filings(
        self,
        company: Company,
        fiscal_years: set[int],
        forms: frozenset[str] = frozenset({"10-K"}),
    ) -> list[Filing]:
        """Annual reports for the given fiscal years, newest first.

        Amendments (10-K/A) are excluded by default because they often contain only
        the changed part of the report.
        """
        found: dict[str, Filing] = {}
        xbrl_labels = self.fiscal_year_labels(company)
        # A fiscal year can end up to a year before the calendar year it is named after.
        oldest_wanted = min(fiscal_years) - 1
        for page in self._submission_pages(company):
            columns = zip(
                page["form"],
                page["accessionNumber"],
                page["filingDate"],
                page["reportDate"],
                page["primaryDocument"],
                strict=True,
            )
            page_oldest_filing_year = None
            for form, accession, filed, reported, document in columns:
                filed_date = date.fromisoformat(filed)
                page_oldest_filing_year = filed_date.year
                if form not in forms or not reported:
                    continue
                found.setdefault(
                    accession,
                    Filing(
                        company=company,
                        form=form,
                        accession_number=accession,
                        filing_date=filed_date,
                        report_date=date.fromisoformat(reported),
                        primary_document=document,
                    ),
                )
            # Pages run newest to oldest; stop once a page reaches filings older than needed.
            if page_oldest_filing_year is not None and page_oldest_filing_year < oldest_wanted:
                break
        # Older filings may follow an older naming convention; label only the recent ones.
        recent = [f for f in found.values() if f.report_date.year >= oldest_wanted]
        labels = consistent_labels(
            [
                (f.accession_number, f.report_date, xbrl_labels.get(f.accession_number))
                for f in recent
            ]
        )
        labelled = [
            replace(f, fiscal_year_label=labels.get(f.accession_number)) for f in found.values()
        ]
        wanted = [f for f in labelled if f.fiscal_year in fiscal_years]
        return sorted(wanted, key=lambda f: f.report_date, reverse=True)

    def download_filing(self, filing: Filing) -> str:
        return self.get_bytes(filing.url).decode("utf-8", errors="replace")

    # ------------------------------------------------------------------ XBRL facts

    def fiscal_year_labels(self, company: Company) -> dict[str, int]:
        """Fiscal year of each 10-K, by accession number, as reported in its XBRL data."""
        return fiscal_year_labels(self.company_facts(company))

    def company_facts(self, company: Company) -> list[Fact]:
        """All values the company reported in 10-K filings, from the XBRL company facts API."""
        data = self.get_json(f"{SEC_DATA}/api/xbrl/companyfacts/CIK{company.cik10}.json")
        return list(parse_company_facts(data, company.ticker))


# A fiscal year that ends in the first days of January is named after the year before
# (52/53-week years ending "on the Saturday nearest December 31").
_YEAR_END_GRACE = timedelta(days=10)


def consistent_labels(
    filings: list[tuple[str, date, int | None]],
) -> dict[str, int]:
    """One fiscal-year label per 10-K, consistent across the company's filings.

    A company names its fiscal years the same way every year, so the label is the year the
    period ends in plus a fixed offset (Walmart: +0 for the year ended January 2025, called
    fiscal 2025; Home Depot: -1 for the year ended February 2025, called fiscal 2024). The
    offset is the most common one among the XBRL labels (DocumentFiscalYearFocus), so one
    mis-tagged filing cannot give two 10-Ks the same fiscal year, as happened with Kroger.
    """
    offsets = Counter(
        label - (report - _YEAR_END_GRACE).year for _, report, label in filings if label is not None
    )
    if not offsets:
        return {}
    offset = offsets.most_common(1)[0][0]
    out = {}
    for accession, report, label in filings:
        derived = (report - _YEAR_END_GRACE).year + offset
        if label is not None and label != derived:
            log.warning(
                "%s: XBRL says fiscal %s but the company's convention gives %s; using %s",
                accession,
                label,
                derived,
                derived,
            )
        out[accession] = derived
    return out


def fiscal_year_labels(facts: list[Fact]) -> dict[str, int]:
    """Most common XBRL fiscal year among each filing's facts (its DocumentFiscalYearFocus)."""
    counts: dict[str, Counter[int]] = defaultdict(Counter)
    for fact in facts:
        if fact.fiscal_year is not None:
            counts[fact.accession_number][fact.fiscal_year] += 1
    return {accession: c.most_common(1)[0][0] for accession, c in counts.items()}


def parse_company_facts(data: dict[str, Any], ticker: str) -> Iterator[Fact]:
    seen: set[tuple[str, str, str, str | None, str, float]] = set()
    for taxonomy, concepts in data.get("facts", {}).items():
        for concept, body in concepts.items():
            for unit, entries in body.get("units", {}).items():
                for entry in entries:
                    if entry.get("form") != "10-K":
                        continue
                    key = (
                        concept,
                        unit,
                        entry["end"],
                        entry.get("start"),
                        entry["accn"],
                        entry["val"],
                    )
                    if key in seen:
                        continue
                    seen.add(key)
                    yield Fact(
                        ticker=ticker,
                        taxonomy=taxonomy,
                        concept=concept,
                        unit=unit,
                        value=float(entry["val"]),
                        period_start=date.fromisoformat(entry["start"])
                        if entry.get("start")
                        else None,
                        period_end=date.fromisoformat(entry["end"]),
                        fiscal_year=entry.get("fy"),
                        fiscal_period=entry.get("fp"),
                        form=entry["form"],
                        accession_number=entry["accn"],
                        frame=entry.get("frame"),
                    )
