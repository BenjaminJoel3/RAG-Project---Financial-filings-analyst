# Eval report: full mode

Run 2026-12-12T14-20-07Z at commit `557283f` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.969 | 0.8696 | 0.5268 | 1.0 | 1.0 | 0.0 | 0.9583 | 0.9167 | 1.1176 | 2 | 1.0 | 3.868 | 6.836 | 0.0311 | 2.1115 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.9444 | 0.6167 | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1 | 1.0 | 3.664 | 4.682 | 0.0266 | 0.9576 |
| narrative | 12 | 1.0 | 0.8917 |  |  |  | 1.0 | 0.0 | 0.9583 | 0.9167 | 1.0833 | 2 |  | 6.432 | 7.869 | 0.0567 | 0.6805 |
| refusal | 10 |  |  |  |  |  | 1.0 |  |  |  | 0.7 | 2 |  | 3.36 | 5.554 | 0.0134 | 0.1337 |
| yoy_change | 10 | 1.0 | 0.95 | 0.6 | 0.2033 | 1.0 | 1.0 | 0.0 |  |  | 2.0 | 2 | 1.0 | 6.114 | 7.032 | 0.034 | 0.3397 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 1 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9069 | 0.625 | 0.4111 | 1.0 | 1.0 | 0.0 | 1.0 | 2.6765 | 4 | 1.0 | 6.416 | 7.854 | 0.0358 | 1.2157 |
| comparison | 10 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 | 3.2 | 4 | 1.0 | 7.029 | 7.854 | 0.0381 | 0.3812 |
| ratio | 11 | 1.0 | 0.8182 | 0.3636 | 0.2727 | 1.0 | 1.0 | 0.0 |  | 3.0 | 3 | 1.0 | 6.43 | 7.762 | 0.0358 | 0.3933 |
| yoy_change | 13 | 1.0 | 0.9103 | 0.8462 | 0.5282 | 1.0 | 1.0 | 0.0 |  | 2.0 | 2 | 1.0 | 5.701 | 8.487 | 0.0339 | 0.4412 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 0 |
