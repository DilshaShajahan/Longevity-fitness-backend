import datetime as dt
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.assessments.models import Assessment

URL = "/api/v1/assessments/"


def payload(client, **overrides):
    data = {
        "client": client.pk, "weight_kg": "70.00", "height_cm": "175.00",
        "body_fat_percentage": "22.50", "muscle_mass_kg": "30.00", "notes": "Baseline",
    }
    data.update(overrides)
    return data


def test_create_calculates_bmi_automatically(api, client_obj):
    response = api.post(URL, payload(client_obj), format="json")
    assert response.status_code == 201
    assert response.data["bmi"] == "22.9"  # 70 / 1.75^2 = 22.857
    assert response.data["bmi_category"] == "Normal"
    assert response.data["report_status"] is None
    assert Assessment.objects.get().bmi == Decimal("22.9")


def test_client_supplied_bmi_is_ignored(api, client_obj):
    response = api.post(URL, payload(client_obj, bmi="99.9"), format="json")
    assert response.status_code == 201 and response.data["bmi"] == "22.9"


def test_update_recalculates_bmi(api, client_obj):
    created = api.post(URL, payload(client_obj), format="json")
    response = api.patch(f"{URL}{created.data['id']}/", {"weight_kg": "80.00"}, format="json")
    assert response.status_code == 200
    assert response.data["bmi"] == "26.1" and response.data["bmi_category"] == "Overweight"


@pytest.mark.parametrize(
    "field,value",
    [
        ("weight_kg", "-5"), ("weight_kg", "19.99"), ("weight_kg", "500.01"), ("weight_kg", "abc"),
        ("height_cm", "0"), ("height_cm", "49.9"), ("height_cm", "261"),
        ("body_fat_percentage", "1.99"), ("body_fat_percentage", "70.01"), ("body_fat_percentage", "-1"),
        ("muscle_mass_kg", "0"), ("muscle_mass_kg", "-3"),
    ],
)
def test_invalid_measurements_rejected(api, client_obj, field, value):
    response = api.post(URL, payload(client_obj, **{field: value}), format="json")
    assert response.status_code == 400
    assert field in response.data
    assert not Assessment.objects.exists()


def test_muscle_mass_cannot_exceed_body_weight(api, client_obj):
    response = api.post(URL, payload(client_obj, weight_kg="60.00", muscle_mass_kg="61.00"), format="json")
    assert response.status_code == 400 and "muscle_mass_kg" in response.data


def test_muscle_mass_check_applies_on_partial_update(api, client_obj):
    created = api.post(URL, payload(client_obj), format="json")
    response = api.patch(f"{URL}{created.data['id']}/", {"muscle_mass_kg": "75.00"}, format="json")
    assert response.status_code == 400


def test_missing_fields_rejected(api, client_obj):
    response = api.post(URL, {"client": client_obj.pk}, format="json")
    assert response.status_code == 400
    assert {"weight_kg", "height_cm", "body_fat_percentage", "muscle_mass_kg"} <= set(response.data)


def test_future_assessed_at_rejected(api, client_obj):
    future = (timezone.now() + dt.timedelta(days=2)).isoformat()
    assert api.post(URL, payload(client_obj, assessed_at=future), format="json").status_code == 400


def test_inactive_client_rejected(api, client_obj):
    client_obj.is_active = False
    client_obj.save()
    assert api.post(URL, payload(client_obj), format="json").status_code == 400


def test_session_must_belong_to_same_client(api, other_client, session_obj):
    response = api.post(URL, payload(other_client, session=session_obj.pk), format="json")
    assert response.status_code == 400 and "session" in response.data


def test_assessment_linked_to_session_and_trainer(api, session_obj):
    response = api.post(
        URL, payload(session_obj.client, session=session_obj.pk, trainer=session_obj.trainer_id), format="json"
    )
    assert response.status_code == 201


def test_list_retrieve_filter_delete(api, client_obj, other_client):
    a = api.post(URL, payload(client_obj), format="json")
    api.post(URL, payload(other_client, weight_kg="90.00"), format="json")
    assert api.get(URL).data["count"] == 2
    assert api.get(URL, {"client": client_obj.pk}).data["count"] == 1
    assert api.get(f"{URL}{a.data['id']}/").status_code == 200
    assert api.delete(f"{URL}{a.data['id']}/").status_code == 204
    assert api.get(f"{URL}{a.data['id']}/").status_code == 404


def test_requires_authentication(anon_api, db):
    assert anon_api.get(URL).status_code == 401


def test_orm_calculates_bmi_on_save(client_obj):
    a = Assessment.objects.create(
        client=client_obj, weight_kg=Decimal("100"), height_cm=Decimal("180"),
        body_fat_percentage=Decimal("25"), muscle_mass_kg=Decimal("40"),
    )
    assert a.bmi == Decimal("30.9") and a.bmi_category == "Obese"


def test_database_check_constraints(client_obj):
    with pytest.raises(IntegrityError), transaction.atomic():
        Assessment.objects.create(
            client=client_obj, weight_kg=Decimal("60"), height_cm=Decimal("170"),
            body_fat_percentage=Decimal("20"), muscle_mass_kg=Decimal("70"),  # muscle > weight
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Assessment.objects.create(
            client=client_obj, weight_kg=Decimal("60"), height_cm=Decimal("170"),
            body_fat_percentage=Decimal("90"), muscle_mass_kg=Decimal("30"),
        )
