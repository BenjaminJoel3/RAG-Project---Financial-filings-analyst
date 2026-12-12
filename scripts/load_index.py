"""Load chunks (with embeddings) and XBRL facts into Postgres.

Usage:
    python scripts/load_index.py                         # the frozen eval corpus
    python scripts/load_index.py --corpus data           # your own ingestion output
    python scripts/load_index.py --embedder hashing      # no model download (tests, smoke runs)
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from filings_rag.config import Settings
from filings_rag.context import add_context
from filings_rag.corpus import corpus_files, read_jsonl
from filings_rag.db import connect, init_schema, replace_facts, upsert_chunks
from filings_rag.embeddings import make_embedder

log = logging.getLogger("load_index")


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("evals/corpus"))
    parser.add_argument("--embedder", default=settings.embedding_model)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    embedder = make_embedder(args.embedder)
    conn = connect(settings.database_url)
    init_schema(conn, embedder.dimension)

    for path in corpus_files(args.corpus / "chunks"):
        started = time.perf_counter()
        count = upsert_chunks(conn, add_context(read_jsonl(path)), embedder)
        log.info("%s: %d chunks in %.1fs", path.name, count, time.perf_counter() - started)
    for path in corpus_files(args.corpus / "facts"):
        ticker = path.name.split(".")[0]
        log.info("%s: %d facts", ticker, replace_facts(conn, ticker, read_jsonl(path)))


if __name__ == "__main__":
    main()
