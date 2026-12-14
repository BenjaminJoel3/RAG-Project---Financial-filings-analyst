"""Load golden items, and keep the held-out test split sealed.

The test split is scored once, at the end of the project, so its numbers are honest: no
choice was ever tuned on it. Loading it needs final=True (run_eval --final), and its
SHA-256 is committed next to it, so an edit to the file fails CI.
"""

from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from pathlib import Path

from filings_rag.corpus import read_jsonl

GOLDEN_DIR = Path("evals/golden")
TEST_FILE = "test.jsonl"
CHECKSUM_FILE = "test.sha256"


class SealedSplitError(RuntimeError):
    pass


def is_test_split(path: Path) -> bool:
    return path.name == TEST_FILE


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_seal(path: Path) -> None:
    """Raise if the test split differs from the checksum committed with it."""
    expected = (path.parent / CHECKSUM_FILE).read_text().split()[0]
    if file_sha256(path) != expected:
        raise SealedSplitError(
            f"{path} does not match {CHECKSUM_FILE}: the sealed test split was edited"
        )


def load_items(paths: list[Path], final: bool = False) -> list[dict]:
    """Items from each file, tagged with "set" (the file name without extension)."""
    items = []
    for path in paths:
        if is_test_split(path):
            if not final:
                raise SealedSplitError(
                    f"{path} is the sealed test split; it is scored once, with --final"
                )
            check_seal(path)
        items += [{**item, "set": path.name.split(".")[0]} for item in read_jsonl(path)]
    return items


def split(
    items: list[dict], test_share: float, seed: int = 20261212, keep_in_dev: set[str] = frozenset()
) -> tuple[list[dict], list[dict]]:
    """Stratified dev/test split: about test_share of every category goes to test.

    Items in keep_in_dev (ones already used for tuning) always stay in dev; the test share
    is drawn from the rest of each category, so the overall test share is still met where
    the category has enough untouched items.
    """
    rng = random.Random(seed)
    by_category: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        by_category[item["category"]].append(item)
    dev: list[dict] = []
    test: list[dict] = []
    for category in sorted(by_category):
        rows = by_category[category]
        fresh = [r for r in rows if r["id"] not in keep_in_dev]
        wanted = min(len(fresh), round(len(rows) * test_share))
        chosen = {r["id"] for r in rng.sample(fresh, wanted)}
        test += [r for r in rows if r["id"] in chosen]
        dev += [r for r in rows if r["id"] not in chosen]
    return dev, test
