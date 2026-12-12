# Eval report: full mode

Run 2026-12-12T13-21-27Z at commit `0126e43` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr | numeric_exact | refusal_accuracy | false_refusal_rate | key_point_recall | judge_correct | latency_p50_s | latency_p95_s | mean_cost_usd | total_cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 | 0.969 | 0.8696 | 0.5268 | 0.913 | 0.9559 | 0.0517 | 0.9167 | 0.8333 | 3.435 | 5.189 | 0.0231 | 1.569 |
| figure_lookup | 36 | 1.0 | 1.0 | 0.9444 | 0.6167 | 0.9722 | 0.9722 | 0.0278 |  |  | 3.458 | 5.2 | 0.0239 | 0.8604 |
| narrative | 12 | 1.0 | 0.8917 |  |  |  | 1.0 | 0.0 | 0.9167 | 0.8333 | 3.871 | 6.202 | 0.0299 | 0.3585 |
| refusal | 10 |  |  |  |  |  | 1.0 |  |  |  | 1.35 | 3.36 | 0.0099 | 0.0988 |
| yoy_change | 10 | 1.0 | 0.95 | 0.6 | 0.2033 | 0.7 | 0.8 | 0.2 |  |  | 3.883 | 5.189 | 0.0251 | 0.2513 |
