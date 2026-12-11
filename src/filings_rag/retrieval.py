"""Find the filing chunks most relevant to a question.

Stage 2 is the naive baseline: one search over all chunks, no query rewriting, no
reranker. Filters exist so later stages (and evals) can narrow by company, year and
10-K Item.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import psycopg

from filings_rag.embeddings import Embedder


@dataclass(frozen=True)
class Filters:
    tickers: tuple[str, ...] = ()
    fiscal_years: tuple[int, ...] = ()
    items: tuple[str, ...] = ()

    def where(self) -> tuple[str, list[object]]:
        clauses: list[str] = []
        params: list[object] = []
        for column, values in (
            ("ticker", self.tickers),
            ("fiscal_year", self.fiscal_years),
            ("item", self.items),
        ):
            if values:
                clauses.append(f"{column} = ANY(%s)")
                params.append(list(values))
        return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    ticker: str
    company_name: str
    fiscal_year: int
    item: str
    item_title: str
    kind: str
    source_url: str
    text: str
    score: float

    @property
    def label(self) -> str:
        """Human-readable citation, e.g. 'Apple Inc. 10-K FY2024, Item 7'."""
        return (
            f"{self.company_name} 10-K FY{self.fiscal_year}, Item {self.item} ({self.item_title})"
        )


_SELECT = (
    "SELECT chunk_id, ticker, company_name, fiscal_year, item, item_title, kind, "
    "source_url, text, {score} AS score FROM chunks"
)


def _rows_to_chunks(rows: list[tuple]) -> list[RetrievedChunk]:
    return [RetrievedChunk(*row[:9], score=float(row[9])) for row in rows]


@dataclass
class Retriever:
    conn: psycopg.Connection
    embedder: Embedder
    mode: str = "vector"  # "vector" or "fulltext"
    _modes: tuple[str, ...] = field(default=("vector", "fulltext"), repr=False)

    def __post_init__(self) -> None:
        if self.mode not in self._modes:
            raise ValueError(f"mode must be one of {self._modes}")

    def search(
        self, query: str, k: int = 5, filters: Filters | None = None
    ) -> list[RetrievedChunk]:
        where, params = (filters or Filters()).where()
        if self.mode == "vector":
            vector = np.asarray(self.embedder.embed_query(query), dtype=np.float32)
            sql = (
                _SELECT.format(score="1 - (embedding <=> %s)")
                + where
                + " ORDER BY embedding <=> %s LIMIT %s"
            )
            rows = self.conn.execute(sql, [vector, *params, vector, k]).fetchall()
        else:
            # Any question word may match (OR); ranking rewards chunks that match more of them.
            terms = " | ".join(re.findall(r"[A-Za-z0-9]+", query)) or "''"
            match = "tsv @@ to_tsquery('english', %s)"
            where = (where + " AND " + match) if where else (" WHERE " + match)
            sql = (
                _SELECT.format(score="ts_rank_cd(tsv, to_tsquery('english', %s))")
                + where
                + " ORDER BY score DESC LIMIT %s"
            )
            rows = self.conn.execute(sql, [terms, *params, terms, k]).fetchall()
        return _rows_to_chunks(rows)
