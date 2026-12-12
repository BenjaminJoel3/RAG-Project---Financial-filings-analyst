import pytest

from filings_rag.tools.calculator import CalculationError, calculate


def test_percent_change_rounds_to_two_places_like_the_scorer():
    calc = calculate("percent_change", 391_035e6, 383_285e6)
    assert calc.result == 2.02 and calc.unit == "percent"
    assert calc.as_text().endswith("= 2.02%")


def test_percent_change_from_a_negative_base_uses_its_size():
    assert calculate("percent_change", 50, -100).result == 150.0


def test_change_ratio_percent_of_and_sum():
    assert calculate("change", 14_806, 15_143).result == -337
    assert calculate("ratio", 3, 4).result == 0.75
    assert calculate("percent_of", 93_736, 391_035).result == 23.97
    assert calculate("sum", 1.5, 2).result == 3.5


@pytest.mark.parametrize(
    "operation, a, b",
    [("ratio", 1, 0), ("percent_change", 1, 0), ("divide", 1, 2), ("change", 1, None)],
)
def test_errors(operation, a, b):
    with pytest.raises(CalculationError):
        calculate(operation, a, b)
