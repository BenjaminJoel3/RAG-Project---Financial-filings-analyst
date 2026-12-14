"""Find the evidence chunks for each numeric golden item (see evaluation/evidence.py).

Kept apart from the golden files so it can be rebuilt whenever the corpus or chunking
changes, without touching reviewed items. Items whose figures come from more than one filing
(cross-company comparisons) have no single evidence chunk and are skipped.

Usage:
    python scripts/build_evidence.py         # writes evals/golden/evidence.jsonl
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from filings_rag.corpus import corpus_files, read_jsonl
from filings_rag.evaluation.evidence import evidence_chunks, gold_inputs

CORPUS = Path("evals/corpus/chunks")
GOLDEN = Path("evals/golden")
GOLDEN_FILES = ("dev.jsonl", "dev_extra.jsonl", "v2_candidates.jsonl")  # v2 covers test too


def main() -> None:
    by_filing: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for path in corpus_files(CORPUS):
        for chunk in read_jsonl(path):
            by_filing[(chunk["ticker"], chunk["fiscal_year"])].append(chunk)

    rows = []
    missing = []
    for name in GOLDEN_FILES:
        if not (GOLDEN / name).exists():
            continue
        for item in read_jsonl(GOLDEN / name):
            values, unit = gold_inputs(item)
            if not values or len(item["gold_sources"]) != 1:
                continue
            source = item["gold_sources"][0]
            filing = by_filing[(source["ticker"], source["fiscal_year"])]
            found = evidence_chunks(filing, values, unit)
            if not found:
                missing.append(item["id"])
            rows.append({"id": item["id"], "evidence_chunks": found})

    out = GOLDEN / "evidence.jsonl"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"wrote {len(rows)} items to {out}; no evidence found for {missing or 'none'}")


if __name__ == "__main__":
    main()
