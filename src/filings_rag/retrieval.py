"""Find the filing chunks most relevant to a question.

Three modes: vector (semantic), fulltext (Postgres keyword search) and hybrid, which
fuses both with reciprocal rank fusion. Filters narrow the search to companies, fiscal
years and 10-K Items; query.filters_for() reads them from the question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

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
    context: str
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
    "source_url, context, text, {score} AS score FROM chunks"
)


def _rows_to_chunks(rows: list[tuple]) -> list[RetrievedChunk]:
    return [RetrievedChunk(*row[:10], score=float(row[10])) for row in rows]


# Filings and analysts name the same line items differently ("revenue" vs "net sales").
# Keyword search adds these alternatives; vector search handles them on its own.
FINANCE_SYNONYMS: dict[str, tuple[str, ...]] = {
    "revenue": ("revenues", "sales", "net sales", "net revenues", "total net sales"),
    "revenues": ("revenue", "sales", "net sales", "net revenues"),
    "sales": ("revenue", "revenues"),
    "net income": ("net earnings", "earnings", "net income attributable"),
    "profit": ("net income", "net earnings", "operating income"),
    "earnings per share": ("eps", "per share", "diluted"),
    "eps": ("earnings per share", "per share", "diluted"),
    "operating income": ("operating profit", "income from operations"),
    "cash flow": ("cash provided by operating activities", "operating activities"),
    "capex": ("capital expenditures", "purchases of property and equipment"),
    "headcount": ("employees", "full-time employees"),
}


def keyword_terms(query: str) -> list[str]:
    """Words of the query plus the words of any finance synonyms it triggers."""
    lowered = query.lower()
    extra = [
        alt
        for phrase, alternatives in FINANCE_SYNONYMS.items()
        if re.search(rf"\b{re.escape(phrase)}\b", lowered)
        for alt in alternatives
    ]
    words = re.findall(r"[a-z0-9]+", " ".join([lowered, *extra]))
    return list(dict.fromkeys(words))


def reciprocal_rank_fusion(
    rankings: list[list[RetrievedChunk]], k: int, rrf_k: int = 60
) -> list[RetrievedChunk]:
    """Merge ranked lists by summing 1 / (rrf_k + rank); the fused score replaces each score.

    RRF needs no score calibration between methods (cosine similarity and ts_rank_cd are on
    different scales), which is why it is the usual default for hybrid search.
    """
    scores: dict[str, float] = {}
    chunks: dict[str, RetrievedChunk] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
            chunks.setdefault(chunk.chunk_id, chunk)
    ordered = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)[:k]
    return [replace(chunks[chunk_id], score=scores[chunk_id]) for chunk_id in ordered]


MODES = ("vector", "fulltext", "hybrid")


@dataclass
class Retriever:
    """Search chunks by meaning (vector), by words (fulltext), or both fused (hybrid)."""

    conn: psycopg.Connection
    embedder: Embedder
    mode: str = "hybrid"
    candidates: int = 50  # per method, before fusion in hybrid mode

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")

    def search(
        self, query: str, k: int = 5, filters: Filters | None = None
    ) -> list[RetrievedChunk]:
        filters = filters or Filters()
        if self.mode == "vector":
            return self._vector(query, k, filters)
        if self.mode == "fulltext":
            return self._fulltext(query, k, filters)
        n = max(k, self.candidates)
        return reciprocal_rank_fusion(
            [self._vector(query, n, filters), self._fulltext(query, n, filters)], k
        )

    def _vector(self, query: str, k: int, filters: Filters) -> list[RetrievedChunk]:
        where, params = filters.where()
        vector = np.asarray(self.embedder.embed_query(query), dtype=np.float32)
        sql = (
            _SELECT.format(score="1 - (embedding <=> %s)")
            + where
            + " ORDER BY embedding <=> %s LIMIT %s"
        )
        return _rows_to_chunks(self.conn.execute(sql, [vector, *params, vector, k]).fetchall())

    def _fulltext(self, query: str, k: int, filters: Filters) -> list[RetrievedChunk]:
        where, params = filters.where()
        # Any question word may match (OR). ts_rank weighs how often the words appear,
        # divided by 1 + log(length) so long narrative chunks don't win on volume alone.
        # (ts_rank_cd, which rewards words appearing close together, scored worse on the
        # dev set: table rows rarely hold the question's words side by side.)
        terms = " | ".join(keyword_terms(query)) or "''"
        match = "tsv @@ to_tsquery('english', %s)"
        where = (where + " AND " + match) if where else (" WHERE " + match)
        sql = (
            _SELECT.format(score="ts_rank(tsv, to_tsquery('english', %s), 1)")
            + where
            + " ORDER BY score DESC LIMIT %s"
        )
        return _rows_to_chunks(self.conn.execute(sql, [terms, *params, terms, k]).fetchall())
