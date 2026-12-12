"""Review golden items one at a time and mark them reviewed.

For each unreviewed item it shows the question, the gold answer and where to check it (the
filing on EDGAR). Answer y to accept, e to edit the gold answer (and value), d to drop the
item, s to skip it for now, q to save and quit. Progress is saved after every item.

Usage:
    python scripts/review_golden.py                       # evals/golden/v2_candidates.jsonl
    python scripts/review_golden.py evals/golden/dev_manual.jsonl
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from filings_rag.corpus import read_jsonl

MANIFEST = Path("evals/corpus/manifest.json")


def filing_urls() -> dict[tuple[str, int], str]:
    if not MANIFEST.exists():
        return {}
    manifest = json.loads(MANIFEST.read_text())
    return {
        (ticker, f["fiscal_year"]): f["source_url"]
        for ticker, filings in manifest["filings"].items()
        for f in filings
    }


def save(path: Path, items: list[dict]) -> None:
    path.write_text("".join(json.dumps(i) + "\n" for i in items))


def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "evals/golden/v2_candidates.jsonl")
    items = list(read_jsonl(path))
    urls = filing_urls()
    todo = [i for i in items if not i.get("reviewed")]
    print(f"{len(todo)} of {len(items)} items to review in {path}\n")
    for n, item in enumerate(todo, start=1):
        print(f"[{n}/{len(todo)}] {item['id']} ({item['category']})")
        print(f"  Q: {item['question']}")
        print(f"  Gold: {item['gold_answer']}")
        for source in item.get("gold_sources", []):
            url = urls.get((source["ticker"], source["fiscal_year"]), "")
            print(f"  Check: {source['ticker']} FY{source['fiscal_year']} {url}")
        choice = input("  [y]es / [e]dit / [d]rop / [s]kip / [q]uit: ").strip().lower()
        if choice == "q":
            break
        if choice == "d":
            items.remove(item)
        elif choice == "e":
            item["gold_answer"] = input("  New gold answer: ").strip() or item["gold_answer"]
            if "gold_value" in item:
                value = input(f"  New gold value [{item['gold_value']}]: ").strip()
                if value:
                    item["gold_value"] = float(value.replace(",", ""))
            item["reviewed"] = True
        elif choice == "y":
            item["reviewed"] = True
        save(path, items)
        print()
    save(path, items)
    left = sum(1 for i in items if not i.get("reviewed"))
    print(f"saved {path}; {left} items still to review")


if __name__ == "__main__":
    main()
