# Eval report: retrieval mode

Run 2026-12-12T18-21-14Z at commit `9355c7f` on evals/golden/dev.jsonl (68 items). Retriever: fulltext (none), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.9914 | 0.7826 | 0.4938 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.8333 | 0.5259 |
| narrative | 12 | 1.0 | 0.9583 |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 | 1.0 | 0.6 | 0.3783 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.6522 to 0.8913

## All dev items (102): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- |
| 102 | 1.0 | 0.975 | 0.7143 | 0.4583 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9471 | 0.5833 | 0.3903 |
| comparison | 10 | 1.0 | 1.0 |  |  |
| ratio | 11 | 1.0 | 0.9273 | 0.2727 | 0.1091 |
| yoy_change | 13 | 1.0 | 0.9231 | 0.8462 | 0.6282 |
