# Eval report: retrieval mode

Run 2026-12-11T18-33-41Z at commit `c2d122a` on evals/golden/dev.jsonl (68 items). Retriever: fulltext (none), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 (+0.397) | 0.9885 (+0.672) | 0.7826 | 0.4938 |
| figure_lookup | 36 | 1.0 (+0.472) | 1.0 (+0.717) | 0.8333 | 0.5259 |
| narrative | 12 | 1.0 (+0.333) | 0.9444 (+0.611) |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 (+0.200) | 1.0 (+0.583) | 0.6 | 0.3783 |

Changes in brackets are against evals/reports/stage2-retrieval-fulltext.json.
