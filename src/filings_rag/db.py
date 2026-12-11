"""Postgres storage: filing chunks with embeddings and full-text vectors, and XBRL facts."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from filings_rag.embeddings import Embedder


def connect(database_url: str) -> psycopg.Connection:
    """Connect to any Postgres 13+ with pgvector available: Docker, Postgres.app, Neon..."""
    conn = psycopg.connect(database_url, autocommit=True)
    try:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    except psycopg.Error as exc:
        conn.close()
        raise RuntimeError(
            "This Postgres server does not have the pgvector extension available. Use a "
            "server that includes it (the docker compose image, Postgres.app, Neon) or "
            "install it: https://github.com/pgvector/pgvector#installation"
        ) from exc
    register_vector(conn)
    return conn


def init_schema(conn: psycopg.Connection, dimension: int) -> None:
    """Create tables and indexes. Recreates `chunks` if the embedding size changed."""
    existing = conn.execute(
        """
        SELECT atttypmod FROM pg_attribute
        WHERE attrelid = to_regclass('chunks') AND attname = 'embedding'
        """
    ).fetchone()
    has_context = conn.execute(
        """
        SELECT 1 FROM pg_attribute
        WHERE attrelid = to_regclass('chunks') AND attname = 'context' AND NOT attisdropped
        """
    ).fetchone()
    # The chunks table is a derived index: rebuild it when its shape changes.
    if existing and (existing[0] != dimension or not has_context):
        conn.execute("DROP TABLE chunks")
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id         text PRIMARY KEY,
            ticker           text NOT NULL,
            company_name     text NOT NULL,
            fiscal_year      integer NOT NULL,
            form             text NOT NULL,
            accession_number text NOT NULL,
            source_url       text NOT NULL,
            item             text NOT NULL,
            item_title       text NOT NULL,
            kind             text NOT NULL,
            context          text NOT NULL DEFAULT '',
            text             text NOT NULL,
            embedding        vector({dimension}) NOT NULL,
            tsv              tsvector GENERATED ALWAYS AS
                                 (to_tsvector('english', context || ' ' || text)) STORED
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
        "ON chunks USING hnsw (embedding vector_cosine_ops)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS chunks_filter_idx ON chunks (ticker, fiscal_year, item)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS facts (
            ticker           text NOT NULL,
            taxonomy         text NOT NULL,
            concept          text NOT NULL,
            unit             text NOT NULL,
            value            double precision NOT NULL,
            period_start     date,
            period_end       date NOT NULL,
            fiscal_year      integer,
            fiscal_period    text,
            form             text NOT NULL,
            accession_number text NOT NULL,
            frame            text
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS facts_lookup_idx ON facts (ticker, concept, period_end)"
    )


CHUNK_COLUMNS = (
    "chunk_id",
    "ticker",
    "company_name",
    "fiscal_year",
    "form",
    "accession_number",
    "source_url",
    "item",
    "item_title",
    "kind",
    "context",
    "text",
)
FACT_COLUMNS = (
    "ticker",
    "taxonomy",
    "concept",
    "unit",
    "value",
    "period_start",
    "period_end",
    "fiscal_year",
    "fiscal_period",
    "form",
    "accession_number",
    "frame",
)


def search_text(row: dict[str, object]) -> str:
    context = str(row.get("context") or "")
    return f"{context}\n\n{row['text']}" if context else str(row["text"])


def upsert_chunks(
    conn: psycopg.Connection,
    rows: list[dict[str, object]],
    embedder: Embedder,
    batch_size: int = 256,
) -> int:
    """Embed and store chunks; existing chunk ids are replaced.

    Rows may carry a "context" header (see context.py); it is embedded and keyword-indexed
    with the text.
    """
    placeholders = ", ".join(["%s"] * (len(CHUNK_COLUMNS) + 1))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in CHUNK_COLUMNS[1:] + ("embedding",))
    sql = (
        f"INSERT INTO chunks ({', '.join(CHUNK_COLUMNS)}, embedding) VALUES ({placeholders}) "
        f"ON CONFLICT (chunk_id) DO UPDATE SET {updates}"
    )
    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]
        vectors = embedder.embed_documents([search_text(r) for r in batch])
        with conn.cursor() as cur:
            cur.executemany(
                sql,
                [
                    tuple(r.get(c, "") if c == "context" else r[c] for c in CHUNK_COLUMNS)
                    + (np.asarray(v, dtype=np.float32),)
                    for r, v in zip(batch, vectors, strict=True)
                ],
            )
    return len(rows)


def replace_facts(conn: psycopg.Connection, ticker: str, rows: Iterable[dict[str, object]]) -> int:
    rows = list(rows)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM facts WHERE ticker = %s", (ticker,))
        with cur.copy(f"COPY facts ({', '.join(FACT_COLUMNS)}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(tuple(row.get(c) for c in FACT_COLUMNS))
    return len(rows)
