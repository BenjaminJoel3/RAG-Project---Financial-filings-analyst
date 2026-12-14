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
from types import SimpleNamespace

from filings_rag.config import Settings
from filings_rag.corpus import read_jsonl
from filings_rag.db import connect
from filings_rag.embeddings import make_embedder
from filings_rag.evaluation.evidence import first_evidence_rank, gold_inputs
from filings_rag.evaluation.failures import breakdown, classify
from filings_rag.evaluation.golden import load_items
from filings_rag.evaluation.scoring import (
    GoldSource,
    first_relevant_rank,
    key_point_recall,
    numeric_match,
    recall_at_k,
    reciprocal_rank,
    states_fiscal_assumption,
)
from filings_rag.evaluation.stats import bootstrap_ci, regression_threshold, spread
from filings_rag.query import filters_for
from filings_rag.retrieval import MODES, Retriever

NUMERIC = ("figure_lookup", "yoy_change", "ratio", "comparison", "ambiguous")
DEFAULT_GOLDEN = (
    Path("evals/golden/dev.jsonl"),
    Path("evals/golden/dev_extra.jsonl"),
    Path("evals/golden/dev_v2.jsonl"),
)
MAIN_SET = "dev"  # the original 68 items: "overall" is always scored on these
TEST_SET = "test"  # the sealed split, never counted as dev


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
    """Scores for the main set (overall and by category), then for each other set."""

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
            out["assumption_stated"] = mean(
                [float(r["assumption_stated"]) for r in answered if "assumption_stated" in r]
            )
            agent_rows = [r for r in answered if "tool_calls" in r]
            if agent_rows:
                calls = [len(r["tool_calls"]) for r in agent_rows]
                out["mean_tool_calls"] = mean([float(c) for c in calls])
                out["max_tool_calls"] = max(calls)
                numeric = [r for r in agent_rows if r["category"] in NUMERIC and not r["refused"]]
                out["facts_sourced"] = mean([float(bool(r["cited_facts"])) for r in numeric])
            out["latency_p50_s"] = percentile([r["latency_s"] for r in answered], 0.5)
            out["latency_p95_s"] = percentile([r["latency_s"] for r in answered], 0.95)
            out["mean_cost_usd"] = mean([r["cost_usd"] for r in answered])
            out["total_cost_usd"] = round(sum(r["cost_usd"] for r in answered), 4)
        return {key: value for key, value in out.items() if value is not None}

    def by_category(rows: list[dict]) -> dict:
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            groups[r["category"]].append(r)
        return {c: block(g) for c, g in sorted(groups.items())}

    sets: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        sets[r["set"]].append(r)
    main = sets.pop(MAIN_SET, None)
    if main is None and len(sets) == 1:
        # One golden file on its own (the sealed test split, say): it is the overall.
        main = sets.pop(next(iter(sets)))
    main = main or results
    summary = {"overall": block(main), "by_category": by_category(main), "ci95": ci95(main, k)}
    if any("answer" in r for r in results):
        summary["failures"] = breakdown(main)
    dev_rows = [r for r in results if r["set"] != TEST_SET]
    if sets and len(dev_rows) > len(main):
        # Golden set v2 dev score: every dev item, original and added, never test items.
        summary["all_dev"] = block(dev_rows)
    summary["sets"] = {
        name: {"overall": block(rows), "by_category": by_category(rows)}
        | ({"failures": breakdown(rows)} if any("answer" in r for r in rows) else {})
        for name, rows in sorted(sets.items())
        if rows is not main
    }
    return summary


def ci95(rows: list[dict], k: int) -> dict[str, tuple[float, float]]:
    """95% bootstrap intervals over items for the main rate metrics."""
    answered = [r for r in rows if "answer" in r]
    per_item = {
        f"evidence_recall@{k}": [
            r[f"evidence_recall@{k}"] for r in rows if r.get("evidence_chunks")
        ],
        "numeric_exact": [float(r["numeric_correct"]) for r in answered if "numeric_correct" in r],
        "refusal_accuracy": [float(r["refusal_correct"]) for r in answered],
        "false_refusal_rate": [float(r["refused"]) for r in answered if not r["expect_refusal"]],
        "judge_correct": [float(r["judge"]["correct"]) for r in answered if r.get("judge")],
    }
    out = {}
    for metric, values in per_item.items():
        interval = bootstrap_ci(values)
        if interval:
            out[metric] = interval
    return out


def markdown(report: dict, baseline: dict | None) -> str:
    summary = report["summary"]
    metrics = list(summary["overall"])
    lines = [
        f"# Eval report: {report['config']['mode']} mode",
        "",
        f"Run {report['run_at']} at commit `{report['config']['commit']}` on "
        f"{report['config']['golden'][0]} ({summary['overall']['items']} items). "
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
    if summary.get("ci95"):
        lines += ["", "95% confidence intervals (bootstrap over items):", ""]
        lines += [f"- {m}: {low} to {high}" for m, (low, high) in summary["ci95"].items()]
    if "repeats" in report:
        lines += [
            "",
            f"Run-to-run spread over {report['repeats']['runs']} runs (mean, sd, range):",
            "",
        ]
        lines += [
            f"- {m}: {v['mean']} ± {v['sd']} ({v['min']} to {v['max']})"
            for m, v in report["repeats"]["spread"].items()
        ]
    if "failures" in summary:
        lines += ["", "Wrong answers by cause:", "", _failure_table(summary["failures"])]
    if "all_dev" in summary:
        everything = summary["all_dev"]
        names = list(everything)
        lines += [
            "",
            f"## All dev items ({everything['items']}): golden set v2 dev score",
            "",
            "| " + " | ".join(names) + " |",
            "|" + " --- |" * len(names),
            "| " + " | ".join(str(everything[n]) for n in names) + " |",
        ]
    for name, block in summary.get("sets", {}).items():
        set_metrics = list(block["overall"])
        lines += [
            "",
            f"## Sealed test split ({block['overall']['items']} items)"
            if name == TEST_SET
            else f"## Items added later: {name} ({block['overall']['items']} items)",
            "",
            "| Slice | " + " | ".join(set_metrics) + " |",
            "| --- |" + " --- |" * len(set_metrics),
        ]
        for slice_name, values in [("overall", block["overall"]), *block["by_category"].items()]:
            cells = ["" if values.get(m) is None else f"{values[m]}" for m in set_metrics]
            lines.append(f"| {slice_name} | " + " | ".join(cells) + " |")
        if "failures" in block:
            lines += ["", "Wrong answers by cause:", "", _failure_table(block["failures"])]
    return "\n".join(lines) + "\n"


def _failure_table(counts: dict[str, int]) -> str:
    rows = ["| Cause | Items |", "| --- | --- |"]
    rows += [f"| {cause} | {count} |" for cause, count in counts.items()]
    return "\n".join(rows)


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("retrieval", "full"), default="retrieval")
    parser.add_argument(
        "--golden",
        type=Path,
        nargs="+",
        default=[p for p in DEFAULT_GOLDEN if p.exists()],
        help="golden files; scores for dev.jsonl are reported as 'overall', others separately",
    )
    parser.add_argument(
        "--pipeline",
        choices=("agent", "rag"),
        default="agent",
        help="full mode: agent uses tools (stage 4); rag answers from one retrieval (stage 3)",
    )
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
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="full mode: answer every item N times and report the run-to-run spread",
    )
    parser.add_argument(
        "--final",
        action="store_true",
        help="allow the sealed test split (evals/golden/test.jsonl); for the final run only",
    )
    parser.add_argument("--out", type=Path, default=Path("evals/reports"))
    parser.add_argument(
        "--save-as",
        help="file name (no extension) instead of the timestamp, e.g. baseline-full-hybrid; "
        "timestamped reports are git-ignored, named ones are meant to be committed",
    )
    args = parser.parse_args()

    items = load_items(args.golden, final=args.final)[: args.limit]
    evidence_path = args.golden[0].with_name("evidence.jsonl")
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
        if args.pipeline == "agent":
            from filings_rag.agent import Agent

            agent = Agent(
                client,
                conn,
                retriever,
                model=settings.answer_model,
                effort=settings.answer_effort,
                k=args.k,
            )
            answerer = SimpleNamespace(answer=lambda question, _chunks: agent.answer(question))
        else:
            answerer = Answerer(client, model=settings.answer_model, effort=settings.answer_effort)
        if args.judge:
            judge = Judge(client, model=settings.judge_model)

    runs: list[list[dict]] = []
    for _ in range(args.repeat if answerer is not None else 1):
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
                if "tool_calls" in answer.extra:
                    result.update(
                        tool_calls=answer.extra["tool_calls"],
                        cited_facts=answer.extra["cited_facts"],
                    )
                if item["category"] in NUMERIC:
                    result["numeric_correct"] = numeric_match(
                        answer.text,
                        item["gold_value"],
                        is_percent=item["gold_unit"] == "percent",
                        per_share=item["gold_unit"] == "USD/shares",
                    )
                if item["category"] == "ambiguous":
                    result["assumption_stated"] = states_fiscal_assumption(answer.text)
                if item.get("key_points"):
                    result["key_point_recall"] = key_point_recall(answer.text, item["key_points"])
                    if judge is not None and item["category"] == "narrative":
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
            if answerer is not None:
                inputs, inputs_unit = gold_inputs(item)
                # What the model actually saw: the agent's own searches, or the RAG chunks.
                seen_texts = [f"{c.context}\n{c.text}" for c in answer.retrieved]
                fact_values = [f["value"] for f in answer.extra.get("facts", {}).values()]
                result["failure_cause"] = classify(
                    result, inputs, inputs_unit, seen_texts, fact_values
                )
            results.append(result)
            print(f"[{n}/{len(items)}] {item['id']}: rank={rank}", flush=True)
        runs.append(results)

    run_at = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    report = {
        "run_at": run_at,
        "config": {
            "mode": args.mode,
            "golden": [str(p) for p in args.golden],
            "pipeline": args.pipeline if answerer else None,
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
        "summary": summarise(runs[0], args.k),
        "results": runs[0],
    }
    if len(runs) > 1:
        per_run = [summarise(r, args.k)["overall"] for r in runs]
        report["repeats"] = {
            "runs": len(runs),
            "overall": per_run,
            "spread": {
                metric: spread([run[metric] for run in per_run])
                for metric in per_run[0]
                if metric.startswith(GATED) and all(metric in run for run in per_run)
            },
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
            report["summary"]["overall"],
            baseline["summary"]["overall"],
            args.max_regression,
            baseline.get("repeats", {}).get("spread"),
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


def regressed(
    current: dict, baseline: dict, tolerance: float, noise: dict | None = None
) -> list[str]:
    """Gated metrics that fell by more than the tolerance, or than the baseline's
    run-to-run range when the baseline was run with --repeat."""
    out = []
    for metric, before in baseline.items():
        if not metric.startswith(GATED) or metric not in current:
            continue
        threshold = regression_threshold(tolerance, (noise or {}).get(metric))
        if current[metric] < before - threshold:
            out.append(f"{metric} {before} -> {current[metric]} (allowed drop {threshold:.3f})")
    return out


if __name__ == "__main__":
    main()
