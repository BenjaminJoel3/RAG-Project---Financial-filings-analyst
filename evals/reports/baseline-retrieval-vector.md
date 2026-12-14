# Eval report: retrieval mode

Run 2026-12-13T13-50-27Z at commit `d7b2569` on evals/golden/dev.jsonl (68 items). Retriever: vector (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 0.9828 | 0.9167 | 0.5652 | 0.3562 |
| figure_lookup | 36 | 1.0 | 0.9306 | 0.6944 | 0.4412 |
| narrative | 12 | 0.9167 | 0.8611 |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 | 0.9333 | 0.1 | 0.05 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.4348 to 0.7174

## All dev items (179): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- |
| 179 | 0.9799 | 0.8876 | 0.5357 | 0.3272 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.8848 | 0.5417 | 0.275 |
| comparison | 10 | 1.0 | 1.0 |  |  |
| ratio | 11 | 1.0 | 1.0 | 0.3636 | 0.1773 |
| yoy_change | 13 | 1.0 | 0.6987 | 0.6923 | 0.3577 |

## Items added later: dev_v2 (77 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 77 | 0.9649 | 0.8596 | 0.4286 | 0.3214 |
| adversarial | 13 |  |  |  |  |
| ambiguous | 14 | 1.0 | 0.9643 |  |  |
| comparison | 5 | 1.0 | 0.9 |  |  |
| figure_lookup | 10 | 1.0 | 0.95 | 0.4 | 0.4 |
| narrative | 24 | 0.9583 | 0.7986 |  |  |
| ratio | 2 | 1.0 | 1.0 | 0.5 | 0.125 |
| refusal | 7 |  |  |  |  |
| yoy_change | 2 | 0.5 | 0.1667 | 0.5 | 0.125 |
