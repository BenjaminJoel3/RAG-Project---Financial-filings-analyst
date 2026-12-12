"""Freeze ingested filings into the eval corpus, with a manifest of checksums.

Takes the chunks and XBRL facts that scripts/ingest.py wrote under DATA_DIR and writes
gzipped copies to evals/corpus/, replacing what is there. Facts are cut to 10-K us-gaap and
dei values for periods ending in the earliest fiscal year covered minus two, which keeps
every figure a 10-K in the corpus reports, prior-year columns included. The manifest lists
every filing and the SHA-256 of every file, so a changed corpus is visible in review.
Filings that ingest.py marked non_standard or failed are left out and listed in the
manifest with the reason.

Usage:
    python scripts/ingest.py                      # about 100 filings into data/
    python scripts/freeze_corpus.py --version v2  # evals/corpus/ and manifest.json
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

from filings_rag.config import Settings
from filings_rag.corpus import corpus_files, read_jsonl

DEST = Path("evals/corpus")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_gz(path: Path, rows: list[dict]) -> None:
    # mtime=0 makes the gzip bytes, and so the checksum, depend on the content only.
    with path.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as fh:
        for row in rows:
            fh.write((json.dumps(row, default=str) + "\n").encode())


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=settings.data_dir)
    parser.add_argument("--version", required=True, help="corpus version label, e.g. v2")
    args = parser.parse_args()

    chunk_files = corpus_files(args.source / "chunks")
    if not chunk_files:
        raise SystemExit(f"no chunk files under {args.source / 'chunks'}; run ingest.py first")

    report_path = args.source / "ingest_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    excluded = {key: entry for key, entry in sorted(report.items()) if entry.get("status") != "ok"}
    filings: dict[str, list[dict]] = defaultdict(list)
    staged = Path(str(DEST) + ".new")
    shutil.rmtree(staged, ignore_errors=True)
    (staged / "chunks").mkdir(parents=True)
    (staged / "facts").mkdir(parents=True)

    for path in chunk_files:
        if path.name.split(".")[0] in excluded:
            continue
        rows = list(read_jsonl(path))
        if not rows:
            continue
        first = rows[0]
        name = path.name.split(".")[0] + ".jsonl.gz"
        write_gz(staged / "chunks" / name, rows)
        filings[first["ticker"]].append(
            {
                "fiscal_year": first["fiscal_year"],
                "accession_number": first["accession_number"],
                "source_url": first["source_url"],
                "chunks": len(rows),
            }
        )

    earliest = min(f["fiscal_year"] for rows in filings.values() for f in rows)
    cutoff = f"{earliest - 2}-01-01"
    for path in corpus_files(args.source / "facts"):
        ticker = path.name.split(".")[0]
        if ticker not in filings:
            continue
        rows = [
            r
            for r in read_jsonl(path)
            if r["form"] == "10-K"
            and r["taxonomy"] in ("us-gaap", "dei")
            and str(r["period_end"]) >= cutoff
        ]
        write_gz(staged / "facts" / f"{ticker}.jsonl.gz", rows)

    files = {str(p.relative_to(staged)): sha256(p) for p in sorted(staged.rglob("*.jsonl.gz"))}
    manifest = {
        "version": args.version,
        "filings": {
            t: sorted(f, key=lambda x: x["fiscal_year"]) for t, f in sorted(filings.items())
        },
        "filing_count": sum(len(f) for f in filings.values()),
        "facts_period_end_from": cutoff,
        # Filings left out, with ingest.py's reason (no MD&A in the 10-K body, and so on).
        "excluded": excluded,
        "sha256": files,
    }
    (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    shutil.rmtree(DEST, ignore_errors=True)
    staged.rename(DEST)
    size = sum(p.stat().st_size for p in DEST.rglob("*.gz")) / 1e6
    print(
        f"froze {manifest['filing_count']} filings from {len(filings)} companies into {DEST} "
        f"({size:.1f} MB); facts from {cutoff}"
    )
    for key, entry in excluded.items():
        print(f"  left out {key}: {entry['status']} ({entry.get('reason', '')})")


if __name__ == "__main__":
    main()
