"""Deterministic arithmetic for the agent, so it never does sums in its head.

Rounding follows the scorer: percentages to two decimal places, amounts unrounded.
"""

from __future__ import annotations

from dataclasses import dataclass

OPERATIONS = ("change", "percent_change", "ratio", "percent_of", "sum")


@dataclass(frozen=True)
class Calculation:
    operation: str
    inputs: dict[str, float]
    result: float
    unit: str
    expression: str

    def as_text(self) -> str:
        if self.unit == "percent":
            return f"{self.expression} = {self.result:.2f}%"
        return f"{self.expression} = {self.result:,.4f}".rstrip("0").rstrip(".")


class CalculationError(ValueError):
    pass


def calculate(operation: str, a: float, b: float | None = None) -> Calculation:
    """Run one operation.

    change          a - b             (a = later or first value, b = earlier or second)
    percent_change  (a - b) / |b| * 100
    ratio           a / b
    percent_of      a / b * 100        (margins and shares, e.g. net income / revenue)
    sum             a + b
    """
    if operation not in OPERATIONS:
        raise CalculationError(f"operation must be one of {OPERATIONS}")
    if b is None:
        raise CalculationError(f"{operation} needs two values, a and b")
    a, b = float(a), float(b)
    if operation in ("percent_change", "ratio", "percent_of") and b == 0:
        raise CalculationError("cannot divide by zero")
    if operation == "change":
        result, unit, expr = a - b, "amount", f"{a:,} - {b:,}"
    elif operation == "sum":
        result, unit, expr = a + b, "amount", f"{a:,} + {b:,}"
    elif operation == "percent_change":
        result, unit, expr = (a - b) / abs(b) * 100, "percent", f"({a:,} - {b:,}) / |{b:,}| x 100"
    elif operation == "ratio":
        result, unit, expr = a / b, "ratio", f"{a:,} / {b:,}"
    else:
        result, unit, expr = a / b * 100, "percent", f"{a:,} / {b:,} x 100"
    if unit == "percent":
        result = round(result, 2)
    return Calculation(operation, {"a": a, "b": b}, result, unit, expr)
