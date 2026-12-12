# 0004: Score retrieval at chunk level, then fix what that metric exposes

**Status:** accepted

**Context.** The stage 2 full eval (vector retrieval, Claude Opus 5.5) refused 64% of
answerable questions and got only 15% of numeric answers right, while section-level
recall@5 was 0.93. Section recall only asks whether *a* chunk from the right filing and Item
came back, and Item 8 of a 10-K holds dozens of table chunks. Checking the vector
baseline's top 5 against the chunks that actually print the gold figure gave 0.11 for figure
lookups and 0.10 for year-on-year items: the answer model rarely saw the number, so it
refused, as instructed. Looking at the misses showed why: a table chunk such as
`| Total net sales | 383,285 | 394,328 |` carries no company, statement name or unit, and
uses "net sales" where the question says "revenue".

**Decision.**

- Add an evidence metric. `scripts/build_evidence.py` finds, for every numeric golden item,
  the chunks of its filing that print the gold figure (as units, thousands or millions) and
  writes `evals/golden/evidence.jsonl`. The eval reports `evidence_recall@k` and
  `evidence_mrr` beside section recall, and CI gates on them. The file is separate from
  `dev.jsonl` so it can be rebuilt when chunking changes without touching reviewed items.
- Read the company and fiscal year from the question (`query.py`, plain patterns) and
  filter retrieval to them. Ambiguous tickers that are English words (C, MS, LOW, COST,
  TGT) only match by full company name.
- Give every chunk a contextual header at index time (`context.py`): company, fiscal year,
  Item and, for tables, the caption printed above the table, such as "CONSOLIDATED
  STATEMENTS OF OPERATIONS (In millions)". The header is embedded, keyword-indexed and sent
  to the answer model; the frozen chunk text is unchanged.
- Keyword search adds finance synonyms (revenue / net sales / net revenues; net income /
  net earnings; EPS / per share) and ranks with `ts_rank` normalised by length instead of
  `ts_rank_cd`, which favoured long narrative chunks.
- Add hybrid retrieval (vector and keyword, 50 candidates each, fused with reciprocal rank
  fusion) and make it the default mode, subject to the local vector and full evals.
- Let the answer model compute figures that follow directly from cited ones (changes,
  percentage changes, margins), showing the inputs. The numeric scorer applies an
  "in millions" stated in the answer to bare figures.

**Results (full-text retrieval, frozen corpus, k = 5).**

| Metric | Stage 2 | Stage 3 |
| --- | --- | --- |
| Section recall@5 | 0.603 | 1.000 |
| Section MRR | 0.316 | 0.989 |
| Evidence recall@5, figure lookups | 0.056 | 0.833 |
| Evidence recall@5, year-on-year | 0.000 | 0.600 |

At k = 8 evidence recall is 0.917 and 0.800.

**Consequences.**

- The tuning choices above (ranking function, synonyms) were made on the dev split, so
  dev scores now flatter the pipeline. The held-out test split must be scored once, at the
  end, to report honest numbers.
- `chunks` gains a `context` column; `init_schema` rebuilds the table when it is missing,
  so run `make load` again after pulling.
- The keyword-only gains do not prove hybrid search is better. The vector and full evals,
  which need the embedding model and an API key, decide the default mode and k.
