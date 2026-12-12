"""Run the golden dataset through the pipeline and score it.

Modes:
    retrieval   search only; no API key needed, free
    full        search + answer + scoring (+ LLM judge for narrative items with --judge)

Usage:
    python scripts/run_eval.py --mode retrieval
    python scripts/run_eval.py --mode full --judge
    python scripts/run_eval.py --mode retrieval --retriever fulltext \
        --compare evals/reports/baseline-retrieval-fulltext.json
    python scripts/run_eval.py --mode full --judge --save-as baseline-full-hybrid

Each run writes evals/reports/<timestamp>-<mode>-<retriever>.json (every item) and .md
(summary), or <save-as>.json/.md.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from filings_rag.config import Settings
from filings_rag.corpus import read_jsonl
from filings_rag.db import connect
from filings_rag.embeddings import make_embedder
from filings_rag.evaluation.evidence import first_evidence_rank
from filings_rag.evaluation.scoring import (
    GoldSource,
    first_relevant_rank,
    key_point_recall,
    numeric_match,
    recall_at_k,
    reciprocal_rank,
)
from filings_rag.query import filters_for
from filings_rag.retrieval import MODES, Retriever

NUMERIC = ("figure_lookup", "yoy_change")


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 4) if values else None


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 3)


def summarise(results: list[dict], k: int) -> dict:
    by_category: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_category[r["category"]].append(r)

    def block(rows: list[dict]) -> dict:
        retrieval_rows = [r for r in rows if r["gold_sources"]]
        evidence_rows = [r for r in rows if r.get("evidence_chunks")]
        out = {
            "items": len(rows),
            f"recall@{k}": mean([r[f"recall@{k}"] for r in retrieval_rows]),
            "mrr": mean([r["reciprocal_rank"] for r in retrieval_rows]),
            f"evidence_recall@{k}": mean([r[f"evidence_recall@{k}"] for r in evidence_rows]),
            "evidence_mrr": mean([r["evidence_rr"] for r in evidence_rows]),
        }
        answered = [r for r in rows if "answer" in r]
        if answered:
            out["numeric_exact"] = mean(
                [float(r["numeric_correct"]) for r in answered if r["category"] in NUMERIC]
            )
            out["refusal_accuracy"] = mean([float(r["refusal_correct"]) for r in answered])
            out["false_refusal_rate"] = mean(
                [float(r["refused"]) for r in answered if not r["expect_refusal"]]
            )
            out["key_point_recall"] = mean(
                [r["key_point_recall"] for r in answered if "key_point_recall" in r]
            )
            out["judge_correct"] = mean(
                [float(r["judge"]["correct"]) for r in answered if r.get("judge")]
            )
            out["latency_p50_s"] = percentile([r["latency_s"] for r in answered], 0.5)
            out["latency_p95_s"] = percentile([r["latency_s"] for r in answered], 0.95)
            out["mean_cost_usd"] = mean([r["cost_usd"] for r in answered])
            out["total_cost_usd"] = round(sum(r["cost_usd"] for r in answered), 4)
        return {key: value for key, value in out.items() if value is not None}

    return {
        "overall": block(results),
        "by_category": {c: block(rows) for c, rows in sorted(by_category.items())},
    }


def markdown(report: dict, baseline: dict | None) -> str:
    summary = report["summary"]
    metrics = list(summary["overall"])
    lines = [
        f"# Eval report: {report['config']['mode']} mode",
        "",
        f"Run {report['run_at']} at commit `{report['config']['commit']}` on "
        f"{report['config']['golden']} ({summary['overall']['items']} items). "
        f"Retriever: {report['config']['retriever']} ({report['config']['embedder']}), "
        f"k = {report['config']['k']}.",
        "",
        "| Slice | " + " | ".join(metrics) + " |",
        "| --- |" + " --- |" * len(metrics),
    ]
    rows = [("overall", summary["overall"])] + list(summary["by_category"].items())
    for name, values in rows:
        cells = []
        for metric in metrics:
            value = values.get(metric)
            cell = "" if value is None else f"{value}"
            if baseline and value is not None and metric != "items":
                before = (
                    baseline["summary"]["overall"]
                    if name == "overall"
                    else baseline["summary"]["by_category"].get(name, {})
                ).get(metric)
                if isinstance(before, int | float):
                    cell += f" ({value - before:+.3f})"
            cells.append(cell)
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    if baseline:
        lines += ["", f"Changes in brackets are against {report['config']['compare']}."]
    return "\n".join(lines) + "\n"


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("retrieval", "full"), default="retrieval")
    parser.add_argument("--golden", type=Path, default=Path("evals/golden/dev.jsonl"))
    parser.add_argument("--retriever", choices=MODES, default=settings.retrieval_mode)
    parser.add_argument(
        "--filters",
        choices=("auto", "none"),
        default="auto",
        help="auto: search only the companies and years the question names",
    )
    parser.add_argument("--embedder", default=settings.embedding_model)
    parser.add_argument("--k", type=int, default=settings.top_k)
    parser.add_argument("--limit", type=int, help="score only the first N items")
    parser.add_argument(
        "--judge", action="store_true", help="grade narrative answers with the LLM judge"
    )
    parser.add_argument("--compare", type=Path, help="earlier report JSON to compare against")
    parser.add_argument(
        "--max-regression",
        type=float,
        help="with --compare: exit 1 if any overall score drops by more than this (e.g. 0.02)",
    )
    parser.add_argument("--out", type=Path, default=Path("evals/reports"))
    parser.add_argument(
        "--save-as",
        help="file name (no extension) instead of the timestamp, e.g. baseline-full-hybrid; "
        "timestamped reports are git-ignored, named ones are meant to be committed",
    )
    args = parser.parse_args()

    items = list(read_jsonl(args.golden))[: args.limit]
    evidence_path = args.golden.with_name("evidence.jsonl")
    evidence = (
        {row["id"]: row["evidence_chunks"] for row in read_jsonl(evidence_path)}
        if evidence_path.exists()
        else {}
    )
    conn = connect(settings.database_url)
    embedder = (
        make_embedder(args.embedder) if args.retriever != "fulltext" else make_embedder("hashing")
    )
    retriever = Retriever(conn, embedder, mode=args.retriever)

    answerer = judge = None
    if args.mode == "full":
        from filings_rag.answer import Answerer
        from filings_rag.config import make_anthropic_client
        from filings_rag.evaluation.judge import Judge

        client = make_anthropic_client(settings)
        answerer = Answerer(client, model=settings.answer_model, effort=settings.answer_effort)
        if args.judge:
            judge = Judge(client, model=settings.judge_model)

    results = []
    for n, item in enumerate(items, start=1):
        started = time.perf_counter()
        filters = filters_for(item["question"]) if args.filters == "auto" else None
        chunks = retriever.search(item["question"], k=args.k, filters=filters)
        gold = [
            GoldSource(g["ticker"], g["fiscal_year"], tuple(g.get("items", ())))
            for g in item["gold_sources"]
        ]
        rank = first_relevant_rank([(c.ticker, c.fiscal_year, c.item) for c in chunks], gold)
        result = {
            **item,
            "retrieved": [c.chunk_id for c in chunks],
            "first_relevant_rank": rank,
            f"recall@{args.k}": recall_at_k(rank, args.k),
            "reciprocal_rank": reciprocal_rank(rank),
            "retrieval_s": round(time.perf_counter() - started, 3),
        }
        if answerer is not None:
            answer = answerer.answer(item["question"], chunks)
            result.update(
                answer=answer.text,
                cited=answer.cited_chunk_ids,
                refused=answer.refused,
                refusal_correct=answer.refused == item["expect_refusal"],
                latency_s=round(answer.latency_s, 3),
                cost_usd=answer.cost_usd,
                input_tokens=answer.input_tokens,
                output_tokens=answer.output_tokens,
                stop_reason=answer.stop_reason,
            )
            if item["category"] in NUMERIC:
                result["numeric_correct"] = numeric_match(
                    answer.text,
                    item["gold_value"],
                    is_percent=item["gold_unit"] == "percent",
                    per_share=item["gold_unit"] == "USD/shares",
                )
            if item.get("key_points"):
                result["key_point_recall"] = key_point_recall(answer.text, item["key_points"])
                if judge is not None:
                    verdict = judge.grade(
                        item["question"], item["gold_answer"], item["key_points"], answer.text
                    )
                    result["judge"] = vars(verdict)
                    result["cost_usd"] += verdict.cost_usd
        if evidence.get(item["id"]):
            retrieved_ids = [c.chunk_id for c in chunks]
            evidence_rank = first_evidence_rank(retrieved_ids, evidence[item["id"]])
            result.update(
                evidence_chunks=evidence[item["id"]],
                evidence_rank=evidence_rank,
                **{f"evidence_recall@{args.k}": recall_at_k(evidence_rank, args.k)},
                evidence_rr=reciprocal_rank(evidence_rank),
            )
        results.append(result)
        print(f"[{n}/{len(items)}] {item['id']}: rank={rank}", flush=True)

    run_at = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    report = {
        "run_at": run_at,
        "config": {
            "mode": args.mode,
            "golden": str(args.golden),
            "retriever": args.retriever,
            "embedder": args.embedder if args.retriever != "fulltext" else "none",
            "filters": args.filters,
            "k": args.k,
            "answer_model": settings.answer_model if answerer else None,
            "answer_effort": settings.answer_effort if answerer else None,
            "judge_model": settings.judge_model if judge else None,
            "commit": git_commit(),
            "compare": str(args.compare) if args.compare else None,
        },
        "summary": summarise(results, args.k),
        "results": results,
    }
    baseline = json.loads(args.compare.read_text()) if args.compare else None
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / (args.save_as or f"{run_at}-{args.mode}-{args.retriever}")
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2))
    md = markdown(report, baseline)
    stem.with_suffix(".md").write_text(md)
    print("\n" + md)

    if baseline and args.max_regression is not None:
        regressions = regressed(
            report["summary"]["overall"], baseline["summary"]["overall"], args.max_regression
        )
        if regressions:
            print("Regression against baseline: " + ", ".join(regressions))
            raise SystemExit(1)


# Scores where higher is better; latency and cost are reported but not gated here.
GATED = (
    "recall@",
    "mrr",
    "evidence_recall@",
    "evidence_mrr",
    "numeric_exact",
    "refusal_accuracy",
    "key_point_recall",
    "judge_correct",
)


def regressed(current: dict, baseline: dict, tolerance: float) -> list[str]:
    out = []
    for metric, before in baseline.items():
        if not metric.startswith(GATED) or metric not in current:
            continue
        if current[metric] < before - tolerance:
            out.append(f"{metric} {before} -> {current[metric]}")
    return out


if __name__ == "__main__":
    main()
