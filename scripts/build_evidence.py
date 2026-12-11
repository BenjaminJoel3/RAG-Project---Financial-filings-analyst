"""Find the evidence chunks for each numeric golden item (see evaluation/evidence.py).

Kept apart from dev.jsonl so it can be rebuilt whenever the corpus or chunking changes,
without touching the reviewed golden items.

Usage:
    python scripts/build_evidence.py         # writes evals/golden/evidence.jsonl
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from filings_rag.corpus import corpus_files, read_jsonl
from filings_rag.evaluation.evidence import evidence_chunks

CORPUS = Path("evals/corpus/chunks")
GOLDEN = Path("evals/golden")


def gold_values(item: dict) -> tuple[list[float], str]:
    """The figures an answer must read from the filing, and their unit."""
    if item["category"] == "figure_lookup":
        return [float(item["gold_value"])], item["gold_unit"]
    # yoy_change gold answers read "... (from 383,285,000,000 to 391,035,000,000 USD, ...)".
    match = re.search(r"from (-?[\d,.]+) to (-?[\d,.]+) (\S+?),", item["gold_answer"])
    if not match:
        raise ValueError(f"cannot read figures from {item['id']}: {item['gold_answer']}")
    prior, current, unit = match.groups()
    return [float(current.replace(",", "")), float(prior.replace(",", ""))], unit


def main() -> None:
    by_filing: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for path in corpus_files(CORPUS):
        for chunk in read_jsonl(path):
            by_filing[(chunk["ticker"], chunk["fiscal_year"])].append(chunk)

    rows = []
    missing = []
    for item in read_jsonl(GOLDEN / "dev.jsonl"):
        if item["category"] not in ("figure_lookup", "yoy_change"):
            continue
        values, unit = gold_values(item)
        source = item["gold_sources"][0]
        found = evidence_chunks(by_filing[(source["ticker"], source["fiscal_year"])], values, unit)
        if not found:
            missing.append(item["id"])
        rows.append({"id": item["id"], "evidence_chunks": found})

    out = GOLDEN / "evidence.jsonl"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"wrote {len(rows)} items to {out}; no evidence found for {missing or 'none'}")


if __name__ == "__main__":
    main()
