"""get_facts against a real Postgres. Skipped without DATABASE_URL."""

import pytest

from filings_rag.db import init_schema, replace_facts, upsert_chunks
from filings_rag.embeddings import HashingEmbedder
from filings_rag.tools.facts import get_facts
from filings_rag.tools.metrics import METRICS

pytestmark = pytest.mark.integration


def chunk(year, accession):
    return {
        "chunk_id": f"{accession}:8:0000",
        "ticker": "HD",
        "company_name": "Home Depot",
        "fiscal_year": year,
        "form": "10-K",
        "accession_number": accession,
        "source_url": f"https://www.sec.gov/hd-{year}.htm",
        "item": "8",
        "item_title": "Financial Statements",
        "kind": "table",
        "text": "x",
    }


def fact(accession, fy, start, end, value, concept="NetIncomeLoss", unit="USD"):
    return {
        "ticker": "HD",
        "taxonomy": "us-gaap",
        "concept": concept,
        "unit": unit,
        "value": value,
        "period_start": start,
        "period_end": end,
        "fiscal_year": fy,
        "fiscal_period": "FY",
        "form": "10-K",
        "accession_number": accession,
        "frame": None,
    }


@pytest.fixture()
def loaded(conn):
    init_schema(conn, 64)
    upsert_chunks(conn, [chunk(2023, "a23"), chunk(2024, "a24")], HashingEmbedder(64))
    replace_facts(
        conn,
        "HD",
        [
            fact("a23", 2023, "2022-01-31", "2023-01-29", 17_105),
            fact("a23", 2023, "2023-01-30", "2024-01-28", 15_143),
            fact("a23", 2023, "2023-10-30", "2024-01-28", 2_802),  # a quarter: ignored
            # The FY2024 10-K restates FY2023.
            fact("a24", 2024, "2023-01-30", "2024-01-28", 15_000),
            fact("a24", 2024, "2024-01-29", "2025-02-02", 14_806),
            fact("a24", 2024, None, "2025-02-02", 96_000, concept="Assets"),
            fact("a99", 2025, "2025-02-03", "2026-02-01", 14_156),  # not indexed
        ],
    )
    return conn


def test_single_year_comes_from_its_own_filing(loaded):
    values, missing = get_facts(loaded, "HD", METRICS["net_income"], [2023])
    assert [(v.value, v.filing.accession_number) for v in values] == [(15_143, "a23")]
    assert missing == []
    assert values[0].period_end == "2024-01-28"


def test_years_asked_together_come_from_the_latest_filing(loaded):
    values, _ = get_facts(loaded, "HD", METRICS["net_income"], [2024, 2023])
    assert [(v.fiscal_year, v.value, v.filing.accession_number) for v in values] == [
        (2023, 15_000, "a24"),
        (2024, 14_806, "a24"),
    ]


def test_prior_years_only_in_a_later_filing_and_unindexed_years(loaded):
    values, missing = get_facts(loaded, "HD", METRICS["net_income"], [2022, 2025])
    assert [(v.fiscal_year, v.value, v.filing.accession_number) for v in values] == [
        (2022, 17_105, "a23")
    ]
    assert missing == [2025]


def test_balance_sheet_values_are_instants(loaded):
    values, _ = get_facts(loaded, "HD", METRICS["total_assets"], [2024])
    assert values[0].value == 96_000 and values[0].period_start is None
    assert "as of 2025-02-02" in values[0].as_text()
