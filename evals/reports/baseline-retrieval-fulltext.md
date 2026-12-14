# Eval report: retrieval mode

Run 2026-12-12T18-34-58Z at commit `bd94951` on evals/golden/dev.jsonl (68 items). Retriever: fulltext (none), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 (+0.000) | 0.9914 (+0.000) | 0.7826 (+0.000) | 0.4938 (+0.000) |
| figure_lookup | 36 | 1.0 (+0.000) | 1.0 (+0.000) | 0.8333 (+0.000) | 0.5259 (+0.000) |
| narrative | 12 | 1.0 (+0.000) | 0.9583 (+0.000) |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 (+0.000) | 1.0 (+0.000) | 0.6 (+0.000) | 0.3783 (+0.000) |

Changes in brackets are against evals/reports/baseline-retrieval-fulltext.json.

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.6522 to 0.8913

## All dev items (179): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- |
| 179 | 0.9933 | 0.9711 | 0.6786 | 0.4435 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9471 | 0.5833 | 0.3903 |
| comparison | 10 | 1.0 | 1.0 |  |  |
| ratio | 11 | 1.0 | 0.9273 | 0.2727 | 0.1091 |
| yoy_change | 13 | 1.0 | 0.9231 | 0.8462 | 0.6282 |

## Items added later: dev_v2 (77 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 77 | 0.9825 | 0.9649 | 0.5 | 0.369 |
| adversarial | 13 |  |  |  |  |
| ambiguous | 14 | 1.0 | 1.0 |  |  |
| comparison | 5 | 1.0 | 1.0 |  |  |
| figure_lookup | 10 | 1.0 | 1.0 | 0.5 | 0.3667 |
| narrative | 24 | 0.9583 | 0.9167 |  |  |
| ratio | 2 | 1.0 | 1.0 | 0.0 | 0.0 |
| refusal | 7 |  |  |  |  |
| yoy_change | 2 | 1.0 | 1.0 | 1.0 | 0.75 |
