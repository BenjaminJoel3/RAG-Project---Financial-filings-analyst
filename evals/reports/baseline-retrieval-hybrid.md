# Eval report: retrieval mode

Run 2026-12-12T13-16-05Z at commit `0126e43` on evals/golden/dev.jsonl (68 items). Retriever: hybrid (BAAI/bge-small-en-v1.5), k = 5.

| Slice | items | recall@5 | mrr | evidence_recall@5 | evidence_mrr |
| --- | --- | --- | --- | --- | --- |
| overall | 68 | 1.0 (+0.069) | 0.969 (+0.138) | 0.8696 | 0.5268 |
| figure_lookup | 36 | 1.0 (+0.083) | 1.0 (+0.162) | 0.9444 | 0.6167 |
| narrative | 12 | 1.0 (+0.083) | 0.8917 (+0.114) |  |  |
| refusal | 10 |  |  |  |  |
| yoy_change | 10 | 1.0 (+0.000) | 0.95 (+0.080) | 0.6 | 0.2033 |

Changes in brackets are against evals/reports/baseline-retrieval-vector.json.
