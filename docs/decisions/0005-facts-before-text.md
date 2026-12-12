# 0005: Figures from XBRL facts and a calculator, text from search

**Status:** accepted

**Context.** After stage 3, figure lookups were 97% exact, but year-on-year changes were
only 70%. The chunk holding both years' figures reached the model only 60% of the time,
and the model did the arithmetic itself. The XBRL facts behind every golden figure were
already in the `facts` table, unused at answer time.

**Decision.**

- The answerer becomes a tool-using agent (`agent.py`) with three tools: `get_facts`,
  `calculate` and `search_filings`. The prompt says to use facts for figures, the
  calculator for arithmetic and search for anything else. The agent makes at most 8 tool
  calls per question; past the cap, tools return an error telling the model to answer.
- **Metric map** (`tools/metrics.py`). Analyst words map to XBRL concepts in order of
  preference. Revenue is `Revenues`, then `RevenuesNetOfInterestExpense` (banks), then
  `RevenueFromContractWithCustomerExcludingAssessedTax`. Walmart reports both `Revenues`
  (including membership income) and contract revenue, so total revenue comes first. The
  first concept a filing reports wins. Balance-sheet metrics are point-in-time values;
  everything else must cover a full year (at least 340 days), so quarterly values that
  appear in the same 10-K are ignored.
- **Restated figures.** When several years are requested together, each year comes from
  the 10-K of the latest requested year, if that filing reports it. That is how the company
  presents the comparison, and how the golden set computes changes. A single year comes
  from its own 10-K. Otherwise the year comes from the earliest later filing that reports
  it. Only filings in the search index are used, so every figure cites a filing the
  assistant holds.
- **Citations.** Facts and passages are returned as citable search results. Each `source`
  is unique (the filing URL with `#xbrl=<concept>:<period end>` or `#chunk=<id>`), so a
  citation maps back to one fact or chunk without relying on result indexes.
- **Calculator rounding** matches the scorer: percentages to two decimal places.
- **Golden set additions** go in `dev_extra.jsonl`: 13 year-on-year items, 11 margins and
  10 cross-company comparisons, each listing its input figures. `overall` in every report
  still means the original 68 items, so scores stay comparable across stages; the new items
  are reported as their own set.
- **Failure breakdown.** Every full eval sorts wrong answers into the following causes
  (`evaluation/failures.py`):
  - missed refusal
  - wrong refusal
  - retrieval miss (the figures never reached the model)
  - calculation or unit error
  - misread evidence

  The check uses what the model actually saw: its tool results.

**Consequences.**

- A question now takes several model calls, so latency and cost per question rise.
  Automatic prompt caching (`cache_control` on each request) offsets part of the cost of
  resending the conversation on each round.
- The retrieval metrics in a full eval still come from one standalone search per question,
  so they stay comparable with stages 2 and 3. They no longer describe what the agent saw;
  the failure breakdown does.
- The stage 3 answerer stays available as `--pipeline rag` for comparison.
- The numeric grounding guard (every number in an answer must appear in a tool result)
  is stage 6. Until then, the calculator's outputs are trusted as returned.
