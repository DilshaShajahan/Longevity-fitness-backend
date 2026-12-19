from decimal import Decimal

import pytest

from apps.assessments.calculations import bmi_category, calculate_bmi


@pytest.mark.parametrize(
    "weight,height,expected",
    [("70", "175", "22.9"), (100, 180, "30.9"), (Decimal("50"), Decimal("200"), "12.5"), ("68.5", "165.5", "25.0")],
)
def test_calculate_bmi(weight, height, expected):
    assert calculate_bmi(weight, height) == Decimal(expected)


@pytest.mark.parametrize("weight,height", [(0, 170), (70, 0), (-1, 170), (70, -170)])
def test_calculate_bmi_rejects_non_positive(weight, height):
    with pytest.raises(ValueError):
        calculate_bmi(weight, height)


@pytest.mark.parametrize(
    "bmi,category",
    [("18.4", "Underweight"), ("18.5", "Normal"), ("24.9", "Normal"), ("25", "Overweight"), ("29.9", "Overweight"), ("30", "Obese")],
)
def test_bmi_category(bmi, category):
    assert bmi_category(bmi) == category
