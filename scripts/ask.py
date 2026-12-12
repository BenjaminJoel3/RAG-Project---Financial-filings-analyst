"""Ask a question about the indexed filings from the command line.

Usage:
    python scripts/ask.py "What was Apple's total revenue for fiscal year 2024?"
    python scripts/ask.py --show-chunks "How did NVIDIA's net income change from 2023 to 2024?"
    python scripts/ask.py --pipeline rag "..."    # stage 3: one retrieval, no tools
"""

from __future__ import annotations

import argparse

from filings_rag.agent import Agent
from filings_rag.answer import Answerer
from filings_rag.config import Settings, make_anthropic_client
from filings_rag.db import connect
from filings_rag.embeddings import make_embedder
from filings_rag.query import filters_for
from filings_rag.retrieval import MODES, Retriever


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--retriever", choices=MODES, default=settings.retrieval_mode)
    parser.add_argument("--k", type=int, default=settings.top_k)
    parser.add_argument("--pipeline", choices=("agent", "rag"), default="agent")
    parser.add_argument(
        "--show-chunks", action="store_true", help="print tool calls and what was retrieved"
    )
    args = parser.parse_args()

    embedder = make_embedder(
        settings.embedding_model if args.retriever != "fulltext" else "hashing"
    )
    conn = connect(settings.database_url)
    retriever = Retriever(conn, embedder, mode=args.retriever)
    client = make_anthropic_client(settings)
    if args.pipeline == "agent":
        answer = Agent(
            client,
            conn,
            retriever,
            model=settings.answer_model,
            effort=settings.answer_effort,
            k=args.k,
        ).answer(args.question)
        if args.show_chunks:
            for call in answer.extra["tool_calls"]:
                print(f"  {call['name']}({call['input']}) -> {call['summary']}")
            print()
    else:
        filters = filters_for(args.question)
        chunks = retriever.search(args.question, k=args.k, filters=filters)
        if args.show_chunks:
            print(f"Filters: {filters}")
            for n, chunk in enumerate(chunks, start=1):
                print(
                    f"  {n}. {chunk.chunk_id} ({chunk.kind}, score {chunk.score:.4f}) {chunk.label}"
                )
            print()
        answer = Answerer(
            client, model=settings.answer_model, effort=settings.answer_effort
        ).answer(args.question, chunks)
    print(answer.render())
    print(f"\n({answer.latency_s:.1f}s, ${answer.cost_usd:.4f})")


if __name__ == "__main__":
    main()
