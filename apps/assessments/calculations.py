"""Pure BMI helpers (no Django imports so they are trivially unit-testable)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def calculate_bmi(weight_kg, height_cm) -> Decimal:
    """BMI = weight (kg) / height (m)^2, rounded half-up to one decimal place."""
    weight = Decimal(str(weight_kg))
    height_m = Decimal(str(height_cm)) / Decimal(100)
    if weight <= 0 or height_m <= 0:
        raise ValueError("weight and height must be positive")
    return (weight / (height_m * height_m)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def bmi_category(bmi) -> str:
    """WHO adult BMI categories."""
    value = Decimal(str(bmi))
    if value < Decimal("18.5"):
        return "Underweight"
    if value < Decimal("25"):
        return "Normal"
    if value < Decimal("30"):
        return "Overweight"
    return "Obese"
