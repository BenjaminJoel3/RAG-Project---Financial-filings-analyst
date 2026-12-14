"""Error bars for eval scores.

Two sources of noise, reported separately:

- Item sampling: with 10 year-on-year items, one item moves the score by 10 points. A
  bootstrap over items (resample the items with replacement, recompute the mean) gives a
  95% confidence interval.
- Model sampling: the same item can get a different answer on another run. Running the
  answer eval several times (run_eval --repeat 3) gives the run-to-run spread.

From stage 5 on, a drop only counts as a regression when it is larger than both the fixed
tolerance and the baseline's run-to-run range.
"""

from __future__ import annotations

import random
import statistics


def bootstrap_ci(
    values: list[float], resamples: int = 2000, level: float = 0.95, seed: int = 0
) -> tuple[float, float] | None:
    """Percentile bootstrap interval for the mean of values."""
    if len(values) < 2:
        return None
    rng = random.Random(seed)
    n = len(values)
    means = sorted(statistics.fmean(rng.choices(values, k=n)) for _ in range(resamples))
    low = means[int((1 - level) / 2 * resamples)]
    high = means[min(resamples - 1, int((1 + level) / 2 * resamples))]
    return round(low, 4), round(high, 4)


def spread(values: list[float]) -> dict[str, float]:
    """Mean, standard deviation and range of one metric across repeated runs."""
    return {
        "mean": round(statistics.fmean(values), 4),
        "sd": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def regression_threshold(tolerance: float, baseline_spread: dict | None) -> float:
    """How far a score may fall before it counts: the tolerance or the run-to-run range."""
    if not baseline_spread:
        return tolerance
    return max(tolerance, baseline_spread["max"] - baseline_spread["min"])
