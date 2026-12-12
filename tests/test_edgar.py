import json
from datetime import date

import httpx
import pytest

from filings_rag.ingest.edgar import Company, EdgarClient, RateLimiter, parse_company_facts

UA = "filings-rag-tests test@example.com"


def _columns(rows):
    keys = ["form", "accessionNumber", "filingDate", "reportDate", "primaryDocument"]
    return {k: [r[i] for r in rows] for i, k in enumerate(keys)}


RECENT = _columns(
    [
        ("424B2", "0000000123-25-000900", "2025-11-20", "", "x.htm"),
        ("10-K", "0000000123-25-000500", "2025-11-01", "2025-09-27", "exm-2025.htm"),
        ("10-K/A", "0000000123-25-000400", "2025-02-01", "2024-09-28", "exm-2024a.htm"),
        ("10-Q", "0000000123-25-000300", "2025-01-30", "2024-12-28", "q.htm"),
    ]
)
OLDER = _columns(
    [
        ("10-K", "0000000123-24-000010", "2024-11-01", "2024-09-28", "exm-2024.htm"),
        ("10-K", "0000000123-23-000010", "2023-11-03", "2023-09-30", "exm-2023.htm"),
        ("10-K", "0000000123-22-000010", "2022-10-28", "2022-09-24", "exm-2022.htm"),
    ]
)
EXTRA_PAGE = "CIK0000000123-submissions-001.json"


def _fact(accession, fy, end):
    return {"end": end, "val": 1, "accn": accession, "fy": fy, "fp": "FY", "form": "10-K"}


# The 2025 10-K's XBRL says fiscal year 2024, the way Home Depot labels a year ending in
# early 2025. Filings with no XBRL facts fall back to the year the period ends.
FACTS = {
    "facts": {
        "dei": {
            "DocumentFiscalYearFocus": {
                "units": {
                    "pure": [
                        _fact("0000000123-25-000500", 2025, "2025-09-27"),
                        _fact("0000000123-24-000010", 2024, "2024-09-28"),
                    ]
                }
            }
        }
    }
}


def make_client(tmp_path, requests_log, facts=None):
    def handler(request: httpx.Request) -> httpx.Response:
        requests_log.append(request)
        url = str(request.url)
        if "companyfacts" in url:
            return httpx.Response(200, json=facts or FACTS)
        if url.endswith("company_tickers.json"):
            return httpx.Response(
                200, json={"0": {"cik_str": 123, "ticker": "EXM", "title": "Example Corp"}}
            )
        if url.endswith("CIK0000000123.json"):
            return httpx.Response(
                200, json={"filings": {"recent": RECENT, "files": [{"name": EXTRA_PAGE}]}}
            )
        if url.endswith(EXTRA_PAGE):
            return httpx.Response(200, json=OLDER)
        return httpx.Response(404)

    limiter = RateLimiter(10, clock=lambda: 0.0, sleep=lambda s: None)
    return EdgarClient(UA, tmp_path, transport=httpx.MockTransport(handler), rate_limiter=limiter)


def test_user_agent_must_include_contact_email(tmp_path):
    with pytest.raises(ValueError):
        EdgarClient("no-contact", tmp_path)


def test_requests_send_declared_user_agent(tmp_path):
    log = []
    make_client(tmp_path, log).company("exm")
    assert log[0].headers["User-Agent"] == UA


def test_lists_only_original_10ks_across_pages_for_requested_years(tmp_path):
    client = make_client(tmp_path, [])
    filings = client.list_filings(client.company("EXM"), {2023, 2024, 2025})
    assert [f.fiscal_year for f in filings] == [2025, 2024, 2023]
    assert all(f.form == "10-K" for f in filings)
    assert filings[1].accession_number == "0000000123-24-000010"


def test_responses_are_cached_on_disk(tmp_path):
    log = []
    client = make_client(tmp_path, log)
    client.get_json("https://www.sec.gov/files/company_tickers.json")
    client.get_json("https://www.sec.gov/files/company_tickers.json")
    assert len(log) == 1


def test_rate_limiter_spaces_calls():
    now = [0.0]
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    limiter = RateLimiter(5, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        limiter.wait()
    assert slept == pytest.approx([0.2, 0.2])


def test_rate_limiter_refuses_more_than_sec_allows():
    with pytest.raises(ValueError):
        RateLimiter(11)


def test_company_facts_keep_10k_values_once():
    entry = {
        "start": "2023-10-01",
        "end": "2024-09-28",
        "val": 1250000000,
        "accn": "0000000123-24-000010",
        "fy": 2024,
        "fp": "FY",
        "form": "10-K",
        "frame": "CY2024",
    }
    data = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            entry,
                            dict(entry),  # duplicate row
                            {**entry, "form": "10-Q", "fp": "Q3"},
                        ]
                    }
                }
            }
        }
    }
    facts = list(parse_company_facts(json.loads(json.dumps(data)), "EXM"))
    assert len(facts) == 1
    assert facts[0].value == 1_250_000_000
    assert facts[0].period_end == date(2024, 9, 28)


def test_cik_is_zero_padded():
    assert Company(320193, "AAPL", "Apple Inc.").cik10 == "0000320193"


def test_fiscal_year_comes_from_xbrl_when_it_differs_from_the_period_end_year(tmp_path):
    shifted = {
        "facts": {
            "dei": {
                "DocumentFiscalYearFocus": {
                    "units": {
                        "pure": [
                            _fact("0000000123-25-000500", 2024, "2025-09-27"),
                            _fact("0000000123-24-000010", 2023, "2024-09-28"),
                        ]
                    }
                }
            }
        }
    }
    client = make_client(tmp_path, [], facts=shifted)
    filings = client.list_filings(client.company("EXM"), {2024})
    assert [f.accession_number for f in filings] == ["0000000123-25-000500"]
    assert filings[0].fiscal_year == 2024
    assert filings[0].report_date.year == 2025


def test_labels_follow_the_companys_convention_when_one_filing_is_mis_tagged():
    from datetime import date

    from filings_rag.ingest.edgar import consistent_labels

    # Kroger-style years ending in early February, named after the previous calendar year.
    # The FY2023 filing is mis-tagged as 2024 in XBRL, which would give two "fiscal 2024"s.
    filings = [
        ("a21", date(2022, 1, 29), 2021),
        ("a22", date(2023, 1, 28), 2022),
        ("a23", date(2024, 2, 3), 2024),
        ("a24", date(2025, 2, 1), 2024),
        ("a25", date(2026, 1, 31), 2025),
    ]
    assert consistent_labels(filings) == {
        "a21": 2021,
        "a22": 2022,
        "a23": 2023,
        "a24": 2024,
        "a25": 2025,
    }


def test_labels_for_years_ending_in_the_first_days_of_january_and_without_xbrl():
    from datetime import date

    from filings_rag.ingest.edgar import consistent_labels

    # A 52/53-week year ending January 2, 2021 is fiscal 2020 when the company names years
    # after the December they mostly cover.
    filings = [
        ("a", date(2021, 1, 2), 2020),
        ("b", date(2021, 12, 31), 2021),
        ("c", date(2023, 12, 30), None),
    ]
    assert consistent_labels(filings) == {"a": 2020, "b": 2021, "c": 2023}
    assert consistent_labels([("x", date(2024, 9, 28), None)]) == {}
