"""Download, parse and chunk 10-K filings and XBRL facts into JSONL files under DATA_DIR.

Writes DATA_DIR/ingest_report.json with a status per filing: ok, non_standard (Item 7
missing or very short) or failed. freeze_corpus.py leaves out all but ok filings.

Usage:
    python scripts/ingest.py                    # default ~20 companies, FY2021-2025
    python scripts/ingest.py --tickers AAPL MSFT --years 2023 2024
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict

from filings_rag.config import DEFAULT_FISCAL_YEARS, DEFAULT_TICKERS, Settings
from filings_rag.ingest.chunk import chunk_filing
from filings_rag.ingest.edgar import EdgarClient, EdgarError
from filings_rag.ingest.parse_10k import parse_10k

log = logging.getLogger("ingest")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tickers", nargs="+", default=list(DEFAULT_TICKERS))
    parser.add_argument("--years", nargs="+", type=int, default=list(DEFAULT_FISCAL_YEARS))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    settings = Settings()
    client = EdgarClient(
        settings.sec_user_agent, settings.cache_dir, settings.sec_max_requests_per_second
    )
    chunks_dir = settings.data_dir / "chunks"
    facts_dir = settings.data_dir / "facts"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    facts_dir.mkdir(parents=True, exist_ok=True)

    report_path = settings.data_dir / "ingest_report.json"
    report: dict[str, dict] = json.loads(report_path.read_text()) if report_path.exists() else {}
    for ticker in args.tickers:
        try:
            company = client.company(ticker)
            filings = client.list_filings(company, set(args.years))
        except EdgarError as exc:
            log.error("%s: %s", ticker, exc)
            continue
        missing = set(args.years) - {f.fiscal_year for f in filings}
        if missing:
            log.warning("%s: no 10-K found for fiscal years %s", ticker, sorted(missing))

        for filing in filings:
            key = f"{ticker}_FY{filing.fiscal_year}"
            try:
                sections = parse_10k(client.download_filing(filing))
            except Exception as exc:  # one bad filing must not stop the whole run
                log.error("%s: could not parse: %s", key, exc)
                report[key] = {"status": "failed", "reason": str(exc)}
                continue
            if not sections:
                log.warning("%s: no Item headings or cross-reference index found; skipped", key)
                report[key] = {"status": "failed", "reason": "no Item headings or index"}
                continue
            mdna = next((s for s in sections if s.item == "7"), None)
            status = {"status": "ok"}
            if mdna is None or len(mdna.text) < 5000:
                # Some filers (for example Wells Fargo) keep the annual report in a separate
                # exhibit, so the 10-K itself has no MD&A or financial statements.
                log.warning("%s: Item 7 missing or very short; non-standard layout?", key)
                status = {
                    "status": "non_standard",
                    "reason": f"Item 7 has {len(mdna.text) if mdna else 0} characters",
                }
            chunks = chunk_filing(filing, sections)
            out = chunks_dir / f"{key}.jsonl"
            with out.open("w") as fh:
                for chunk in chunks:
                    fh.write(json.dumps(chunk.to_dict()) + "\n")
            report[key] = {**status, "sections": len(sections), "chunks": len(chunks)}
            log.info("%s: %d sections, %d chunks", key, len(sections), len(chunks))

        facts = client.company_facts(company)
        with (facts_dir / f"{ticker}.jsonl").open("w") as fh:
            for fact in facts:
                fh.write(json.dumps(asdict(fact), default=str) + "\n")
        log.info("%s: %d XBRL facts", ticker, len(facts))
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
