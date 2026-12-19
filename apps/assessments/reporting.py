"""Glue between ORM objects and the framework-independent AI/PDF layers."""
from __future__ import annotations

from apps.ai.schemas import AssessmentSnapshot

from .models import Assessment


def snapshot_from_assessment(assessment: Assessment) -> AssessmentSnapshot:
    client = assessment.client
    assessed_on = assessment.assessed_at.date()
    dob = client.date_of_birth
    age = assessed_on.year - dob.year - ((assessed_on.month, assessed_on.day) < (dob.month, dob.day))
    return AssessmentSnapshot(
        assessment_id=assessment.pk,
        client_name=client.full_name,
        client_age=max(age, 0),
        client_gender=client.gender,
        trainer_name=assessment.trainer.full_name if assessment.trainer else None,
        assessed_at=assessment.assessed_at,
        weight_kg=assessment.weight_kg,
        height_cm=assessment.height_cm,
        bmi=assessment.bmi,
        bmi_category=assessment.bmi_category,
        body_fat_percentage=assessment.body_fat_percentage,
        muscle_mass_kg=assessment.muscle_mass_kg,
        notes=assessment.notes,
    )
