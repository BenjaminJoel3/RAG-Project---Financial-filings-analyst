# Eval report: full mode

Run 2026-12-13T14-45-21Z at commit `d7b2569` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.969 | 0.8696 | 0.5268 | 1.0 | 0.9706 | 0.0 | 0.9583 | 1.0 | 1.1176 | 3 | 1.0 | 4.877 | 8.79 | 0.0339 | 2.3046 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.9444 | 0.6167 | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1 | 1.0 | 4.556 | 9.606 | 0.0287 | 1.0317 |
| narrative | 12 | 1.0 | 0.8917 |  |  |  | 1.0 | 0.0 | 0.9583 | 1.0 | 1.0 | 1 |  | 6.838 | 10.66 | 0.057 | 0.6844 |
| refusal | 10 |  |  |  |  |  | 0.8 |  |  |  | 0.8 | 3 |  | 4.69 | 8.79 | 0.0234 | 0.2339 |
| yoy_change | 10 | 1.0 | 0.95 | 0.6 | 0.2033 | 1.0 | 1.0 | 0.0 |  |  | 2.0 | 2 | 1.0 | 6.626 | 7.757 | 0.0355 | 0.3546 |

95% confidence intervals (bootstrap over items):

- evidence_recall@5: 0.7609 to 0.9565
- numeric_exact: 1.0 to 1.0
- refusal_accuracy: 0.9265 to 1.0
- false_refusal_rate: 0.0 to 0.0
- judge_correct: 1.0 to 1.0

Run-to-run spread over 3 runs (mean, sd, range):

- recall@5: 1.0 ± 0.0 (1.0 to 1.0)
- mrr: 0.969 ± 0.0 (0.969 to 0.969)
- evidence_recall@5: 0.8696 ± 0.0 (0.8696 to 0.8696)
- evidence_mrr: 0.5268 ± 0.0 (0.5268 to 0.5268)
- numeric_exact: 1.0 ± 0.0 (1.0 to 1.0)
- refusal_accuracy: 0.9804 ± 0.0085 (0.9706 to 0.9853)
- key_point_recall: 0.9583 ± 0.0 (0.9583 to 0.9583)
- judge_correct: 1.0 ± 0.0 (1.0 to 1.0)

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 2 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 0 |
| misread_evidence | 0 |
| assumption_unstated | 0 |

## All dev items (179): golden set v2 dev score

| items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | assumption_stated | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 179 | 0.9933 | 0.9303 | 0.7738 | 0.4663 | 1.0 | 0.9721 | 0.0 | 0.9485 | 0.9722 | 1.0 | 1.4525 | 4 | 1.0 | 5.901 | 8.767 | 0.0359 | 6.433 |

## Items added later: dev_extra (34 items)

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | mean_tool_calls | max_tool_calls | facts_sourced | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 34 | 1.0 | 0.9069 | 0.625 | 0.4319 | 1.0 | 1.0 | 0.0 | 1.0 | 2.7353 | 4 | 1.0 | 7.153 | 8.579 | 0.0375 | 1.2749 |
| comparison | 10 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 1.0 | 3.4 | 4 | 1.0 | 8.373 | 9.393 | 0.0403 | 0.4034 |
| ratio | 11 | 1.0 | 0.8182 | 0.3636 | 0.2727 | 1.0 | 1.0 | 0.0 |  | 3.0 | 3 | 1.0 | 7.451 | 8.277 | 0.0374 | 0.411 |
| yoy_change | 13 | 1.0 | 0.9103 | 0.8462 | 0.5667 | 1.0 | 1.0 | 0.0 |  | 2.0 | 2 | 1.0 | 6.222 | 8.029 | 0.0354 | 0.4605 |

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
| overall | 77 | 0.9825 | 0.905 | 0.7143 | 0.3262 | 1.0 | 0.961 | 0.0 | 0.9267 | 0.9583 | 1.0 | 1.1818 | 4 | 1.0 | 5.31 | 8.342 | 0.0371 | 2.8534 |
| adversarial | 13 |  |  |  |  |  | 0.7692 |  |  |  |  | 0.4615 | 2 |  | 2.734 | 14.077 | 0.026 | 0.3376 |
| ambiguous | 14 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 |  |  | 1.0 | 1.0 | 1 | 1.0 | 4.791 | 5.4 | 0.0294 | 0.411 |
| comparison | 5 | 1.0 | 1.0 |  |  | 1.0 | 1.0 | 0.0 | 0.6 |  |  | 3.2 | 4 | 1.0 | 7.747 | 8.342 | 0.04 | 0.2001 |
| figure_lookup | 10 | 1.0 | 0.95 | 0.8 | 0.3567 | 1.0 | 1.0 | 0.0 |  |  |  | 1.0 | 1 | 1.0 | 4.772 | 5.31 | 0.0283 | 0.2832 |
| narrative | 24 | 0.9583 | 0.8368 |  |  |  | 1.0 | 0.0 | 0.9948 | 0.9583 |  | 1.0 | 1 |  | 7.026 | 7.913 | 0.0566 | 1.3577 |
| ratio | 2 | 1.0 | 0.75 | 0.0 | 0.0 | 1.0 | 1.0 | 0.0 |  |  |  | 3.0 | 3 | 1.0 | 7.864 | 7.864 | 0.0366 | 0.0733 |
| refusal | 7 |  |  |  |  |  | 1.0 |  |  |  |  | 1.5714 | 4 |  | 4.689 | 9.092 | 0.0168 | 0.1173 |
| yoy_change | 2 | 1.0 | 0.75 | 1.0 | 0.5 | 1.0 | 1.0 | 0.0 |  |  |  | 2.0 | 2 | 1.0 | 7.655 | 7.655 | 0.0366 | 0.0732 |

Wrong answers by cause:

| Cause | Items |
| --- | --- |
| missed_refusal | 3 |
| wrong_refusal | 0 |
| retrieval_miss | 0 |
| calculation_or_unit | 2 |
| misread_evidence | 1 |
| assumption_unstated | 0 |
