import datetime as dt

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.devices.models import DeviceReading
from apps.scheduling.models import Session

URL = "/api/v1/device-readings/"
DEVICE_KEY = {"HTTP_X_DEVICE_KEY": "test-device-key"}


def payload(session, **overrides):
    data = {
        "device_id": "cryo-chamber-01", "session": session.pk, "intensity": 55,
        "duration_seconds": 600, "temperature_celsius": "36.50",
    }
    data.update(overrides)
    return data


def test_device_can_push_reading_with_api_key(session_obj):
    response = APIClient().post(URL, payload(session_obj), format="json", **DEVICE_KEY)
    assert response.status_code == 201
    reading = DeviceReading.objects.get()
    assert reading.device_id == "cryo-chamber-01" and reading.session_id == session_obj.pk
    assert reading.intensity == 55 and reading.duration_seconds == 600
    assert str(reading.temperature_celsius) == "36.50"
    assert response.data["recorded_at"] is not None


def test_authenticated_user_can_push_reading(api, session_obj):
    assert api.post(URL, payload(session_obj), format="json").status_code == 201


def test_unauthenticated_request_rejected(session_obj):
    response = APIClient().post(URL, payload(session_obj), format="json")
    assert response.status_code == 401
    assert not DeviceReading.objects.exists()


def test_wrong_device_key_rejected(session_obj):
    response = APIClient().post(URL, payload(session_obj), format="json", HTTP_X_DEVICE_KEY="wrong")
    assert response.status_code == 401


@pytest.mark.parametrize(
    "field,value",
    [
        ("intensity", 101), ("intensity", -1), ("intensity", "high"),
        ("duration_seconds", 0), ("duration_seconds", -5), ("duration_seconds", 86401),
        ("temperature_celsius", "150.01"), ("temperature_celsius", "-50.01"), ("temperature_celsius", "hot"),
        ("device_id", "bad id!"), ("device_id", ""), ("device_id", "x" * 65),
    ],
)
def test_invalid_readings_rejected(session_obj, field, value):
    response = APIClient().post(URL, payload(session_obj, **{field: value}), format="json", **DEVICE_KEY)
    assert response.status_code == 400
    assert field in response.data
    assert not DeviceReading.objects.exists()


def test_missing_fields_rejected(db):
    response = APIClient().post(URL, {}, format="json", **DEVICE_KEY)
    assert response.status_code == 400
    assert {"device_id", "session", "intensity", "duration_seconds", "temperature_celsius"} <= set(response.data)


def test_unknown_session_rejected(session_obj):
    data = payload(session_obj)
    data["session"] = 987654
    assert APIClient().post(URL, data, format="json", **DEVICE_KEY).status_code == 400


def test_cancelled_session_rejected(session_obj):
    session_obj.status = Session.Status.CANCELLED
    session_obj.save()
    response = APIClient().post(URL, payload(session_obj), format="json", **DEVICE_KEY)
    assert response.status_code == 400 and "session" in response.data


def test_future_timestamp_rejected(session_obj):
    future = (timezone.now() + dt.timedelta(hours=2)).isoformat()
    response = APIClient().post(URL, payload(session_obj, recorded_at=future), format="json", **DEVICE_KEY)
    assert response.status_code == 400


def test_device_key_cannot_read_data(session_obj):
    client = APIClient()
    client.post(URL, payload(session_obj), format="json", **DEVICE_KEY)
    assert client.get(URL, **DEVICE_KEY).status_code == 403


def test_users_can_list_filter_and_retrieve(api, session_obj):
    api.post(URL, payload(session_obj), format="json")
    api.post(URL, payload(session_obj, device_id="treadmill-02"), format="json")
    assert api.get(URL).data["count"] == 2
    assert api.get(URL, {"device_id": "treadmill-02"}).data["count"] == 1
    assert api.get(URL, {"session": session_obj.pk}).data["count"] == 2
    reading = DeviceReading.objects.first()
    assert api.get(f"{URL}{reading.pk}/").status_code == 200


def test_readings_are_immutable_via_api(api, session_obj):
    api.post(URL, payload(session_obj), format="json")
    reading = DeviceReading.objects.get()
    assert api.put(f"{URL}{reading.pk}/", payload(session_obj), format="json").status_code == 405
    assert api.delete(f"{URL}{reading.pk}/").status_code == 405
