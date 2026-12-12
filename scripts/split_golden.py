"""Split the reviewed v2 candidates into dev_v2.jsonl and the sealed test.jsonl.

About 30% of every category goes to test, counted over the whole golden set (v1 and v2).
The v1 items (dev.jsonl, dev_extra.jsonl) were used for tuning, so they always stay in dev
and the test items are drawn from the new candidates only. The split is seeded, so it is
reproducible. test.sha256 is written next to test.jsonl; CI fails if either changes.

Run it once, after every candidate is reviewed.

Usage:
    python scripts/split_golden.py
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from filings_rag.corpus import read_jsonl
from filings_rag.evaluation.golden import CHECKSUM_FILE, TEST_FILE, file_sha256, split

GOLDEN = Path("evals/golden")
TUNED = ("dev.jsonl", "dev_extra.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-share", type=float, default=0.3)
    parser.add_argument(
        "--allow-unreviewed", action="store_true", help="for a dry run only; never commit"
    )
    args = parser.parse_args()

    if (GOLDEN / TEST_FILE).exists():
        raise SystemExit(f"{GOLDEN / TEST_FILE} exists: the test split is sealed already")
    candidates = list(read_jsonl(GOLDEN / "v2_candidates.jsonl"))
    unreviewed = [c["id"] for c in candidates if not c.get("reviewed")]
    if unreviewed and not args.allow_unreviewed:
        raise SystemExit(f"{len(unreviewed)} candidates are not reviewed, e.g. {unreviewed[:3]}")

    tuned = [item for name in TUNED for item in read_jsonl(GOLDEN / name)]
    dev, test = split(tuned + candidates, args.test_share, keep_in_dev={i["id"] for i in tuned})
    tuned_ids = {i["id"] for i in tuned}
    dev_v2 = [i for i in dev if i["id"] not in tuned_ids]

    def write(path: Path, rows: list[dict]) -> None:
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))

    write(GOLDEN / "dev_v2.jsonl", dev_v2)
    write(GOLDEN / TEST_FILE, test)
    (GOLDEN / CHECKSUM_FILE).write_text(f"{file_sha256(GOLDEN / TEST_FILE)}  {TEST_FILE}\n")

    total = Counter(i["category"] for i in tuned + candidates)
    in_test = Counter(i["category"] for i in test)
    print(f"{'category':<15} {'total':>5} {'test':>5}")
    for category in sorted(total):
        print(f"{category:<15} {total[category]:>5} {in_test[category]:>5}")
    print(f"dev_v2.jsonl: {len(dev_v2)} items; {TEST_FILE}: {len(test)} items (sealed)")


if __name__ == "__main__":
    main()
