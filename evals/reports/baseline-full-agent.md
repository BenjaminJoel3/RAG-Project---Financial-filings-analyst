# Eval report: full mode

Run 2026-12-14T13-06-01Z at commit `05978bd` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.969 | 0.8696 | 0.5268 | 1.0 | 1.0 | 0.0 | 0.9583 | 1.0 | 1.1324 | 4 | 1.0 | 4.388 | 7.041 | 0.0335 | 2.2751 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.9444 | 0.6167 | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1 | 1.0 | 4.075 | 5.159 | 0.0286 | 1.0303 |
| narrative | 12 | 1.0 | 0.8917 |  |  |  | 1.0 | 0.0 | 0.9583 | 1.0 | 1.0 | 1 |  | 6.802 | 9.946 | 0.0562 | 0.6738 |
| refusal | 10 |  |  |  |  |  | 1.0 |  |  |  | 0.9 | 4 |  | 2.934 | 11.246 | 0.0217 | 0.2174 |
| yoy_change | 10 | 1.0 | 0.95 | 0.6 | 0.2033 | 1.0 | 1.0 | 0.0 |  |  | 2.0 | 2 | 1.0 | 6.308 | 7.041 | 0.0354 | 0.3536 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.7609 to 0.9565
- numeric_exact: 1.0 to 1.0
- refusal_accuracy: 1.0 to 1.0
- false_refusal_rate: 0.0 to 0.0
- judge_correct: 1.0 to 1.0

Run-to-run spread over 2 runs (mean, sd, range):

- recall@5: 1.0 ± 0.0 (1.0 to 1.0)
- mrr: 0.969 ± 0.0 (0.969 to 0.969)
- evidence_recall@5: 0.8696 ± 0.0 (0.8696 to 0.8696)
- evidence_mrr: 0.5268 ± 0.0 (0.5268 to 0.5268)
- numeric_exact: 1.0 ± 0.0 (1.0 to 1.0)
- refusal_accuracy: 1.0 ± 0.0 (1.0 to 1.0)
- key_point_recall: 0.9583 ± 0.0 (0.9583 to 0.9583)
- judge_correct: 1.0 ± 0.0 (1.0 to 1.0)

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 0 |
| assumption_unstated | 0 |

## All dev items (179): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 179 | 0.9933 | 0.9308 | 0.7738 | 0.4663 | 1.0 | 0.9888 | 0.0 | 0.9904 | 1.0 | 1.0 | 1.4637 | 4 | 1.0 | 5.506 | 8.64 | 0.0357 | 6.3992 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9069 | 0.625 | 0.4319 | 1.0 | 1.0 | 0.0 | 1.0 | 2.7353 | 4 | 1.0 | 6.642 | 8.64 | 0.0376 | 1.2775 |
| comparison | 10 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 | 3.4 | 4 | 1.0 | 7.895 | 8.64 | 0.0404 | 0.4039 |
| ratio | 11 | 1.0 | 0.8182 | 0.3636 | 0.2727 | 1.0 | 1.0 | 0.0 |  | 3.0 | 3 | 1.0 | 6.636 | 9.09 | 0.0374 | 0.4115 |
| yoy_change | 13 | 1.0 | 0.9103 | 0.8462 | 0.5667 | 1.0 | 1.0 | 0.0 |  | 2.0 | 2 | 1.0 | 6.419 | 8.258 | 0.0355 | 0.462 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 0 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 0 |
| assumption_unstated | 0 |

## Items added later: dev_v2 (77 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 77 | 0.9828 | 0.9066 | 0.7143 | 0.3262 | 1.0 | 0.974 | 0.0 | 1.0 | 1.0 | 1.0 | 1.1948 | 4 | 1.0 | 5.305 | 9.547 | 0.037 | 2.8466 |
| adversarial | 13 | 1.0 | 1.0 |  |  |  | 0.8462 | 0.0 | 1.0 |  |  | 0.4615 | 2 |  | 3.038 | 12.807 | 0.0259 | 0.3367 |
| ambiguous | 14 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1.0 | 1 | 1.0 | 4.473 | 5.413 | 0.0297 | 0.4156 |
| comparison | 5 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 |  |  | 3.4 | 4 | 1.0 | 6.728 | 8.068 | 0.0403 | 0.2014 |
| figure_lookup | 10 | 1.0 | 0.95 | 0.8 | 0.3567 | 1.0 | 1.0 | 0.0 |  |  |  | 1.0 | 1 | 1.0 | 3.875 | 5.491 | 0.028 | 0.2801 |
| narrative | 24 | 0.9583 | 0.8368 |  |  |  | 1.0 | 0.0 | 1.0 | 1.0 |  | 1.0 | 1 |  | 6.374 | 9.547 | 0.0564 | 1.3529 |
| ratio | 2 | 1.0 | 0.75 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |  |  |  | 3.0 | 3 | 1.0 | 7.765 | 7.765 | 0.0371 | 0.0743 |
| refusal | 7 |  |  |  |  |  | 1.0 |  |  |  |  | 1.5714 | 4 |  | 4.795 | 10.49 | 0.0165 | 0.1153 |
| yoy_change | 2 | 1.0 | 0.75 | 1.0 | 0.5 | 1.0 | 1.0 | 0.0 |  |  |  | 2.0 | 2 | 1.0 | 6.774 | 6.774 | 0.0352 | 0.0704 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 2 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 0 |
| assumption_unstated | 0 |
