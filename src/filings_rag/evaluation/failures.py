"""Sort wrong answers by cause, so each stage knows what to fix next.

Causes, checked in this order:

missed_refusal       answered a question it should have refused
wrong_refusal        refused a question the filings answer
retrieval_miss       the figures (or, for narrative items, the right section) never reached
                     the model
calculation_or_unit  the inputs were right but the result was not: an arithmetic slip, a
                     wrong formula, or a figure off by a factor of 1,000
misread_evidence     the model saw the figures but answered with something else (for
                     narrative items: the right section came back but the judge marked the
                     answer wrong)
assumption_unstated  an ambiguous-year question answered with the right figure, but without
                     saying which fiscal year was assumed and when it ended

All checks are deterministic, run on what the eval already records.
"""

from __future__ import annotations

from collections.abc import Iterable

from filings_rag.evaluation.evidence import states
from filings_rag.evaluation.scoring import extract_numbers

CAUSES = (
    "missed_refusal",
    "wrong_refusal",
    "retrieval_miss",
    "calculation_or_unit",
    "misread_evidence",
    "assumption_unstated",
)
DERIVED = ("yoy_change", "ratio", "comparison")


def seen(value: float, unit: str, texts: Iterable[str], fact_values: Iterable[float]) -> bool:
    """Whether a figure reached the model, in a passage or as an XBRL fact."""
    if any(abs(f - value) <= 0.005 * abs(value) for f in fact_values):
        return True
    return any(states(text, value, unit) for text in texts)


def _stated(answer: str, value: float, unit: str) -> bool:
    tolerance = 0.005 if unit == "USD/shares" else 0.005 * abs(value)
    return any(abs(abs(m.value) - abs(value)) <= tolerance for m in extract_numbers(answer))


def _off_by_scale(answer: str, value: float) -> bool:
    for mention in extract_numbers(answer):
        for scale in (1e3, 1e6, 1e9, 1e-3, 1e-6, 1e-9):
            if value and abs(abs(mention.value) * scale - abs(value)) <= 0.005 * abs(value):
                return True
    return False


def classify(
    result: dict,
    inputs: list[float],
    inputs_unit: str,
    texts: list[str],
    fact_values: list[float],
) -> str | None:
    """The cause of a wrong answer, or None when the answer is right."""
    if "answer" not in result:
        return None
    if result["expect_refusal"]:
        return None if result["refused"] else "missed_refusal"
    if result["refused"]:
        return "wrong_refusal"

    category = result["category"]
    if "numeric_correct" in result:
        correct = result["numeric_correct"] and result.get("key_point_recall", 1.0) == 1.0
        if correct:
            return "assumption_unstated" if result.get("assumption_stated") is False else None
        if inputs and not all(seen(v, inputs_unit, texts, fact_values) for v in inputs):
            return "retrieval_miss"
        answer = result["answer"]
        if _off_by_scale(answer, result["gold_value"]):
            return "calculation_or_unit"
        if category in DERIVED and inputs and all(_stated(answer, v, inputs_unit) for v in inputs):
            return "calculation_or_unit"
        return "misread_evidence"

    # Narrative items: the judge's verdict, or key-point recall without a judge.
    if result.get("judge"):
        correct = bool(result["judge"]["correct"])
    else:
        correct = result.get("key_point_recall", 1.0) >= 0.5
    if correct:
        return None
    return "misread_evidence" if result.get("first_relevant_rank") else "retrieval_miss"


def breakdown(results: list[dict]) -> dict[str, int]:
    """Count of wrong answers per cause, every cause listed."""
    counts = dict.fromkeys(CAUSES, 0)
    for r in results:
        cause = r.get("failure_cause")
        if cause:
            counts[cause] += 1
    return counts
