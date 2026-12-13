# Eval report: full mode

Run 2026-12-13T14-55-29Z at commit `d7b2569` on evals/golden/test.jsonl (79 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 79 | 0.9692 | 0.8774 | 0.5556 | 0.2801 | 1.0 | 1.0 | 0.0 | 0.9638 | 0.9375 | 1.0 | 1.4051 | 4 | 1.0 | 5.718 | 8.483 | 0.0364 | 2.8765 |
| adversarial | 6 |  |  |  |  |  | 1.0 |  |  |  |  | 0.1667 | 1 |  | 2.728 | 5.744 | 0.013 | 0.078 |
| ambiguous | 6 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1.0 | 1 | 1.0 | 4.718 | 5.206 | 0.0294 | 0.1763 |
| comparison | 7 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 |  |  | 3.2857 | 4 | 1.0 | 8.192 | 9.283 | 0.0407 | 0.2847 |
| figure_lookup | 20 | 1.0 | 0.975 | 0.7 | 0.3417 | 1.0 | 1.0 | 0.0 |  |  |  | 1.0 | 1 | 1.0 | 4.377 | 4.896 | 0.028 | 0.5603 |
| narrative | 16 | 0.875 | 0.7812 |  |  |  | 1.0 | 0.0 | 0.9479 | 0.9375 |  | 1.0 | 1 |  | 6.564 | 9.292 | 0.0573 | 0.9172 |
| ratio | 6 | 1.0 | 0.6722 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |  |  |  | 3.0 | 3 | 1.0 | 7.149 | 7.963 | 0.0378 | 0.227 |
| refusal | 8 |  |  |  |  |  | 1.0 |  |  |  |  | 0.875 | 2 |  | 5.807 | 8.483 | 0.0347 | 0.2777 |
| yoy_change | 10 | 1.0 | 0.8 | 0.6 | 0.325 | 1.0 | 1.0 | 0.0 |  |  |  | 2.0 | 2 | 1.0 | 6.346 | 6.841 | 0.0355 | 0.3554 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.3889 to 0.7222
- numeric_exact: 1.0 to 1.0
- refusal_accuracy: 1.0 to 1.0
- false_refusal_rate: 0.0 to 0.0
- judge_correct: 0.8125 to 1.0

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 1 |
| assumption_unstated | 0 |

## All dev items (79): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 79 | 0.9692 | 0.8774 | 0.5556 | 0.2801 | 1.0 | 1.0 | 0.0 | 0.9638 | 0.9375 | 1.0 | 1.4051 | 4 | 1.0 | 5.718 | 8.483 | 0.0364 | 2.8765 |

## Items added later: test (79 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 79 | 0.9692 | 0.8774 | 0.5556 | 0.2801 | 1.0 | 1.0 | 0.0 | 0.9638 | 0.9375 | 1.0 | 1.4051 | 4 | 1.0 | 5.718 | 8.483 | 0.0364 | 2.8765 |
| adversarial | 6 |  |  |  |  |  | 1.0 |  |  |  |  | 0.1667 | 1 |  | 2.728 | 5.744 | 0.013 | 0.078 |
| ambiguous | 6 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1.0 | 1 | 1.0 | 4.718 | 5.206 | 0.0294 | 0.1763 |
| comparison | 7 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 |  |  | 3.2857 | 4 | 1.0 | 8.192 | 9.283 | 0.0407 | 0.2847 |
| figure_lookup | 20 | 1.0 | 0.975 | 0.7 | 0.3417 | 1.0 | 1.0 | 0.0 |  |  |  | 1.0 | 1 | 1.0 | 4.377 | 4.896 | 0.028 | 0.5603 |
| narrative | 16 | 0.875 | 0.7812 |  |  |  | 1.0 | 0.0 | 0.9479 | 0.9375 |  | 1.0 | 1 |  | 6.564 | 9.292 | 0.0573 | 0.9172 |
| ratio | 6 | 1.0 | 0.6722 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |  |  |  | 3.0 | 3 | 1.0 | 7.149 | 7.963 | 0.0378 | 0.227 |
| refusal | 8 |  |  |  |  |  | 1.0 |  |  |  |  | 0.875 | 2 |  | 5.807 | 8.483 | 0.0347 | 0.2777 |
| yoy_change | 10 | 1.0 | 0.8 | 0.6 | 0.325 | 1.0 | 1.0 | 0.0 |  |  |  | 2.0 | 2 | 1.0 | 6.346 | 6.841 | 0.0355 | 0.3554 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 1 |
| assumption_unstated | 0 |
