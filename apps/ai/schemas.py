"""Plain data objects exchanged with the AI layer.

The AI layer never touches Django models: it receives an immutable snapshot and
returns text. This keeps providers swappable and trivially testable.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class AssessmentSnapshot:
    assessment_id: int
    client_name: str
    client_age: int | None
    client_gender: str  # "male" | "female" | "other" | "prefer_not_to_say" | ""
    trainer_name: str | None
    assessed_at: datetime
    weight_kg: Decimal
    height_cm: Decimal
    bmi: Decimal
    bmi_category: str
    body_fat_percentage: Decimal
    muscle_mass_kg: Decimal
    notes: str = ""

    @property
    def muscle_percentage(self) -> Decimal:
        return (self.muscle_mass_kg / self.weight_kg * Decimal(100)).quantize(Decimal("0.1"))
