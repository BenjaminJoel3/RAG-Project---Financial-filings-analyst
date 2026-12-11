# 0002: Take the fiscal year label from XBRL data

**Status:** accepted

**Context.** Stage 1 labelled each 10-K with the calendar year its reporting period ends.
Building the eval corpus showed this is wrong for some retailers: Home Depot calls the year
ended 2 February 2025 "fiscal 2024", while Walmart calls the year ended 31 January 2025
"fiscal 2025". A question about "Home Depot's fiscal 2024 revenue" would have been answered
from the wrong filing.

**Decision.** Use the fiscal year in each filing's own XBRL data (the most common `fy` value
among its facts, which follows DocumentFiscalYearFocus). Fall back to the period-end year
only when a filing has no XBRL facts.

**Consequences.** Labels match how each company names its years, which is how analysts ask.
Listing filings now also downloads the company facts file, which ingestion needed anyway and
which is cached.
