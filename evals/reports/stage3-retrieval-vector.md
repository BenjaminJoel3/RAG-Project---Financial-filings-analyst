# Eval report: retrieval mode

Run 2026-12-12T13-16-02Z at commit `0126e43` on evals/golden/dev.jsonl (68 items). Retriever: vector (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 0.9828 (+0.052) | 0.9109 (+0.080) | 0.5435 | 0.3518 |
| figure_lookup | 36 | 1.0 (+0.083) | 0.9167 (+0.079) | 0.6667 | 0.4356 |
| narrative | 12 | 0.9167 (+0.000) | 0.875 (+0.097) |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 (+0.000) | 0.9333 (+0.063) | 0.1 | 0.05 |

Changes in brackets are against evals/reports/baseline-retrieval-vector.json.
