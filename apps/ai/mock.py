"""Deterministic, rule-based stand-in for a real AI provider."""
from __future__ import annotations

from decimal import Decimal

from .base import SummaryGenerator
from .schemas import AssessmentSnapshot

DISCLAIMER = (
    "This summary was generated automatically from the recorded measurements and is "
    "not a medical diagnosis. Please consult a qualified professional before making "
    "significant changes to training or nutrition."
)

_INF = Decimal("1e9")
_BODY_FAT_BANDS = {
    "male": [(5, "essential-fat (very low)"), (13, "athletic"), (17, "fit"), (24, "average"), (_INF, "high")],
    "female": [(13, "essential-fat (very low)"), (20, "athletic"), (24, "fit"), (31, "average"), (_INF, "high")],
    "neutral": [(8, "very low"), (20, "lean to fit"), (28, "average"), (_INF, "high")],
}


def classify_body_fat(percentage: Decimal, gender: str) -> str:
    bands = _BODY_FAT_BANDS.get(gender, _BODY_FAT_BANDS["neutral"])
    for upper, label in bands:
        if percentage <= Decimal(str(upper)):
            return label
    return bands[-1][1]


def classify_muscle(percentage: Decimal) -> str:
    if percentage < Decimal("30"):
        return "below the typical range"
    if percentage <= Decimal("45"):
        return "within the typical range"
    return "above the typical range"


class MockSummaryGenerator(SummaryGenerator):
    """Builds a readable summary from simple, transparent rules."""

    def generate_summary(self, snapshot: AssessmentSnapshot) -> str:
        fat_label = classify_body_fat(snapshot.body_fat_percentage, snapshot.client_gender)
        muscle_pct = snapshot.muscle_percentage
        muscle_label = classify_muscle(muscle_pct)

        who = snapshot.client_name
        if snapshot.client_age is not None:
            who = f"{who} (age {snapshot.client_age})"

        lines = [
            f"Fitness Assessment Summary for {who}",
            "",
            "Overview:",
            (
                f"At a weight of {snapshot.weight_kg} kg and a height of {snapshot.height_cm} cm, "
                f"the BMI is {snapshot.bmi}, which falls in the {snapshot.bmi_category.lower()} category."
            ),
            "",
            "Body composition:",
            f"Body fat is {snapshot.body_fat_percentage}%, which is considered {fat_label}.",
            (
                f"Muscle mass is {snapshot.muscle_mass_kg} kg ({muscle_pct}% of body weight), "
                f"which is {muscle_label}."
            ),
            "",
            "Recommendations:",
        ]
        lines.extend(f"- {item}" for item in self._recommendations(snapshot, fat_label, muscle_label))
        lines += ["", f"Note: {DISCLAIMER}"]
        return "\n".join(lines)

    @staticmethod
    def _recommendations(snapshot: AssessmentSnapshot, fat_label: str, muscle_label: str) -> list[str]:
        recs: list[str] = []
        category = snapshot.bmi_category.lower()
        if category == "underweight":
            recs.append("Increase energy and protein intake gradually and pair it with strength training.")
        elif category in ("overweight", "obese"):
            recs.append("Build up to 150 minutes of moderate cardio per week alongside a modest calorie deficit.")
        else:
            recs.append("Maintain current activity levels and balanced nutrition.")

        if fat_label == "high":
            recs.append("Prioritise fat-loss habits: daily walking, sleep consistency and reduced ultra-processed food.")
        if muscle_label == "below the typical range":
            recs.append("Add progressive resistance training two to three times per week to build lean mass.")
        elif muscle_label == "above the typical range":
            recs.append("Keep up resistance training and ensure adequate mobility and recovery work.")

        recs.append("Re-assess in 8 to 12 weeks to track progress.")
        return recs
