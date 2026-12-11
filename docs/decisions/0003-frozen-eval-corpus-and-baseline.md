# 0003: Freeze the eval corpus and keep the stage 2 pipeline naive

**Status:** accepted

**Context.** Eval scores must change only when the code changes, not when EDGAR data or
parsing changes underneath them. Later stages also need an honest baseline to show their
gains against.

**Decision.**

- Commit a frozen corpus to `evals/corpus/`: chunks and XBRL facts for 12 filings (6
  companies across technology, retail and banking, FY2023 and FY2024), about 2 MB gzipped.
  JPMorgan is left out until its non-standard 10-K layout is handled.
- Stage 2 retrieval is one search over all chunks: no query parsing, metadata filters,
  hybrid search or reranker. Those arrive in stage 3 and are measured against this baseline.
- Answers use Claude Opus 5.5 through the Anthropic API, with retrieved chunks sent as
  search result blocks so every citation points at a chunk id. Effort is `medium`.
- CI gates on a full-text retrieval eval, because it needs no model download; the vector
  retrieval and full answer evals run locally and their results go in each pull request.

**Consequences.** Re-freezing the corpus (for example after a parser fix) invalidates the
recorded baselines, so it must be a deliberate change that re-records them.
