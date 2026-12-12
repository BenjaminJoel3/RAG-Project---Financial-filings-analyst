"""Index and search against a real Postgres with pgvector. Skipped without DATABASE_URL."""

import os
import uuid

import psycopg
import pytest

from filings_rag.db import connect, init_schema, replace_facts, upsert_chunks
from filings_rag.embeddings import HashingEmbedder
from filings_rag.retrieval import Filters, Retriever

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("DATABASE_URL")


@pytest.fixture()
def conn():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not set")
    admin = psycopg.connect(DATABASE_URL, autocommit=True)
    name = f"test_{uuid.uuid4().hex[:8]}"
    admin.execute(f"CREATE DATABASE {name}")
    url = psycopg.conninfo.make_conninfo(DATABASE_URL, dbname=name)
    connection = connect(url)
    yield connection
    connection.close()
    admin.execute(f"DROP DATABASE {name} WITH (FORCE)")
    admin.close()


def row(chunk_id, ticker, year, item, text):
    return {
        "chunk_id": chunk_id,
        "ticker": ticker,
        "company_name": f"{ticker} Inc.",
        "fiscal_year": year,
        "form": "10-K",
        "accession_number": f"acc-{ticker}-{year}",
        "source_url": f"https://www.sec.gov/{ticker}-{year}.htm",
        "item": item,
        "item_title": "Section",
        "kind": "text",
        "text": text,
    }


ROWS = [
    row(
        "a1", "AAPL", 2024, "7", "Net sales increased driven by iPhone and services revenue growth."
    ),
    row("a2", "AAPL", 2023, "7", "Net sales decreased due to lower iPhone revenue."),
    row("a3", "AAPL", 2024, "1A", "Supply chain disruption risk in manufacturing."),
    row("m1", "MSFT", 2024, "7", "Intelligent Cloud revenue increased driven by Azure services."),
]


def test_vector_and_fulltext_search_with_filters(conn):
    embedder = HashingEmbedder()
    init_schema(conn, embedder.dimension)
    assert upsert_chunks(conn, ROWS, embedder) == 4

    vector = Retriever(conn, embedder, mode="vector")
    top = vector.search("Azure cloud revenue", k=1)
    assert top[0].chunk_id == "m1"

    filtered = vector.search(
        "net sales iPhone", k=5, filters=Filters(tickers=("AAPL",), fiscal_years=(2024,))
    )
    assert {c.chunk_id for c in filtered} == {"a1", "a3"}

    fulltext = Retriever(conn, embedder, mode="fulltext")
    hits = fulltext.search("supply chain", k=5)
    assert [c.chunk_id for c in hits] == ["a3"]
    assert hits[0].label == "AAPL Inc. 10-K FY2024, Item 1A (Section)"


def test_hybrid_search_and_context_headers(conn):
    embedder = HashingEmbedder()
    init_schema(conn, embedder.dimension)
    table = {
        **row("t1", "AAPL", 2024, "8", "| Total net sales | 391,035 | 383,285 |"),
        "kind": "table",
        "context": "Apple Inc. 10-K, Item 8. Table: CONSOLIDATED STATEMENTS OF OPERATIONS",
    }
    upsert_chunks(conn, [*ROWS, table], embedder)

    # "operations" appears only in the table's caption, which is keyword-indexed.
    fulltext = Retriever(conn, embedder, mode="fulltext")
    hits = fulltext.search("statements of operations", k=5)
    assert [c.chunk_id for c in hits] == ["t1"]
    assert hits[0].context.endswith("STATEMENTS OF OPERATIONS")

    # Synonyms: "revenue" also searches "sales", so the table is found by keyword too.
    hybrid = Retriever(conn, embedder, mode="hybrid")
    hits = hybrid.search(
        "total revenue", k=3, filters=Filters(tickers=("AAPL",), fiscal_years=(2024,))
    )
    assert "t1" in [c.chunk_id for c in hits]
    assert all(c.ticker == "AAPL" and c.fiscal_year == 2024 for c in hits)


def test_schema_rebuilds_when_the_context_column_is_missing(conn):
    conn.execute("CREATE TABLE chunks (chunk_id text PRIMARY KEY, embedding vector(384))")
    conn.execute("INSERT INTO chunks VALUES ('old', NULL)")
    init_schema(conn, 384)
    assert conn.execute("SELECT count(*) FROM chunks").fetchone()[0] == 0
    upsert_chunks(conn, ROWS[:1], HashingEmbedder(384))


def test_upsert_replaces_existing_chunks(conn):
    embedder = HashingEmbedder()
    init_schema(conn, embedder.dimension)
    upsert_chunks(conn, ROWS, embedder)
    upsert_chunks(conn, [{**ROWS[0], "text": "Replaced text about wearables."}], embedder)
    count, text = conn.execute(
        "SELECT count(*), max(text) FILTER (WHERE chunk_id = 'a1') FROM chunks"
    ).fetchone()
    assert count == 4 and text == "Replaced text about wearables."


def test_schema_rebuilds_when_embedding_size_changes(conn):
    init_schema(conn, 384)
    upsert_chunks(conn, ROWS[:1], HashingEmbedder(384))
    init_schema(conn, 128)
    assert conn.execute("SELECT count(*) FROM chunks").fetchone()[0] == 0
    upsert_chunks(conn, ROWS[:1], HashingEmbedder(128))


def test_facts_are_replaced_per_ticker(conn):
    init_schema(conn, 384)
    fact = {
        "ticker": "AAPL",
        "taxonomy": "us-gaap",
        "concept": "Revenues",
        "unit": "USD",
        "value": 1.0,
        "period_start": "2023-10-01",
        "period_end": "2024-09-28",
        "fiscal_year": 2024,
        "fiscal_period": "FY",
        "form": "10-K",
        "accession_number": "acc",
        "frame": None,
    }
    replace_facts(conn, "AAPL", [fact, fact])
    replace_facts(conn, "AAPL", [fact])
    assert conn.execute("SELECT count(*) FROM facts").fetchone()[0] == 1
