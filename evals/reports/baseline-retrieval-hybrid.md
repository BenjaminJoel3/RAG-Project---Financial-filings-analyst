# Eval report: retrieval mode

Run 2026-12-13T13-49-37Z at commit `d7b2569` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.969 | 0.8696 | 0.5268 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.9444 | 0.6167 |
| narrative | 12 | 1.0 | 0.8917 |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 | 0.95 | 0.6 | 0.2033 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.7609 to 0.9565

## All dev items (179): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- |
| 179 | 0.9933 | 0.9303 | 0.7738 | 0.4663 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9069 | 0.625 | 0.4319 |
| comparison | 10 | 1.0 | 1.0 |  |  |
| ratio | 11 | 1.0 | 0.8182 | 0.3636 | 0.2727 |
| yoy_change | 13 | 1.0 | 0.9103 | 0.8462 | 0.5667 |

## Items added later: dev_v2 (77 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 77 | 0.9825 | 0.905 | 0.7143 | 0.3262 |
| adversarial | 13 |  |  |  |  |
| ambiguous | 14 | 1.0 | 1.0 |  |  |
| comparison | 5 | 1.0 | 1.0 |  |  |
| figure_lookup | 10 | 1.0 | 0.95 | 0.8 | 0.3567 |
| narrative | 24 | 0.9583 | 0.8368 |  |  |
| ratio | 2 | 1.0 | 0.75 | 0.0 | 0.0 |
| refusal | 7 |  |  |  |  |
| yoy_change | 2 | 1.0 | 0.75 | 1.0 | 0.5 |
