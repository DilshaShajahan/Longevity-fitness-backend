import datetime as dt
from decimal import Decimal

import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.ai.base import AIServiceError, SummaryGenerator
from apps.ai.factory import get_summary_generator
from apps.ai.mock import MockSummaryGenerator, classify_body_fat, classify_muscle
from apps.ai.schemas import AssessmentSnapshot
from tests.fakes import FakeGenerator


def make_snapshot(**overrides):
    data = dict(
        assessment_id=1, client_name="Asha Nair", client_age=34, client_gender="female", trainer_name="Ravi Kumar",
        assessed_at=dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone.utc),
        weight_kg=Decimal("70.00"), height_cm=Decimal("175.00"), bmi=Decimal("22.9"), bmi_category="Normal",
        body_fat_percentage=Decimal("27.50"), muscle_mass_kg=Decimal("24.00"),
    )
    data.update(overrides)
    return AssessmentSnapshot(**data)


def test_mock_summary_mentions_key_metrics_and_is_deterministic():
    generator = MockSummaryGenerator()
    first = generator.generate_summary(make_snapshot())
    assert first == generator.generate_summary(make_snapshot())
    for expected in ("Asha Nair", "22.9", "27.50%", "24.00 kg", "not a medical diagnosis"):
        assert expected in first


@pytest.mark.parametrize(
    "overrides,expected",
    [
        (dict(bmi=Decimal("17"), bmi_category="Underweight"), "Increase energy and protein"),
        (dict(bmi=Decimal("31"), bmi_category="Obese"), "150 minutes"),
        (dict(body_fat_percentage=Decimal("40")), "fat-loss"),
        (dict(muscle_mass_kg=Decimal("15")), "resistance training two to three times"),
    ],
)
def test_mock_recommendations_follow_the_data(overrides, expected):
    assert expected in MockSummaryGenerator().generate_summary(make_snapshot(**overrides))


def test_classification_helpers():
    assert classify_body_fat(Decimal("30"), "female") == "average"
    assert classify_body_fat(Decimal("30"), "male") == "high"
    assert classify_body_fat(Decimal("30"), "") == "high"
    assert classify_muscle(Decimal("20")) == "below the typical range"
    assert classify_muscle(Decimal("50")) == "above the typical range"


def test_factory_returns_mock_by_default():
    assert isinstance(get_summary_generator(), MockSummaryGenerator)


def test_factory_swaps_provider_via_settings(settings):
    settings.AI_SUMMARY_GENERATOR = "tests.fakes.FakeGenerator"
    generator = get_summary_generator()
    assert isinstance(generator, FakeGenerator) and isinstance(generator, SummaryGenerator)
    assert generator.generate_summary(make_snapshot()) == "FAKE SUMMARY for Asha Nair"


@pytest.mark.parametrize("path", ["does.not.exist.Generator", "tests.fakes.NotAGenerator"])
def test_factory_rejects_invalid_configuration(settings, path):
    settings.AI_SUMMARY_GENERATOR = path
    with pytest.raises(ImproperlyConfigured):
        get_summary_generator()


def test_ai_service_error_is_an_exception():
    assert issubclass(AIServiceError, Exception)
