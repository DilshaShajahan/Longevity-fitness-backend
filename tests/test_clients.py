import datetime as dt

import pytest

from apps.clients.models import Client
from apps.scheduling.models import Session
from tests.helpers import slot

URL = "/api/v1/clients/"


def payload(**overrides):
    data = {
        "first_name": "Divya", "last_name": "Pillai", "email": "divya@example.com",
        "phone": "+91 98765 43210", "date_of_birth": "1992-03-04", "gender": "female",
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_requires_authentication(anon_api):
    assert anon_api.get(URL).status_code == 401


def test_create_client(api):
    response = api.post(URL, payload(email="Divya@Example.com"), format="json")
    assert response.status_code == 201
    assert response.data["email"] == "divya@example.com"  # normalised
    assert Client.objects.count() == 1


def test_duplicate_email_is_case_insensitive(api, client_obj):
    response = api.post(URL, payload(email="ASHA@example.com"), format="json")
    assert response.status_code == 400
    assert "email" in response.data


@pytest.mark.parametrize(
    "field,value",
    [
        ("email", "not-an-email"),
        ("phone", "abc"),
        ("date_of_birth", (dt.date.today() + dt.timedelta(days=1)).isoformat()),
        ("date_of_birth", "1700-01-01"),
        ("first_name", ""),
        ("gender", "robot"),
    ],
)
def test_invalid_client_data(api, field, value):
    response = api.post(URL, payload(**{field: value}), format="json")
    assert response.status_code == 400
    assert field in response.data


def test_missing_required_fields(api):
    response = api.post(URL, {}, format="json")
    assert response.status_code == 400
    assert {"first_name", "last_name", "email", "date_of_birth"} <= set(response.data)


def test_list_search_and_filter(api, client_obj, other_client):
    other_client.is_active = False
    other_client.save()
    assert api.get(URL).data["count"] == 2
    assert api.get(URL, {"search": "asha"}).data["count"] == 1
    assert api.get(URL, {"is_active": "false"}).data["results"][0]["email"] == "vikram@example.com"


def test_retrieve_update_patch(api, client_obj):
    detail = f"{URL}{client_obj.pk}/"
    assert api.get(detail).data["first_name"] == "Asha"
    assert api.patch(detail, {"phone": "+919000000000"}, format="json").status_code == 200
    client_obj.refresh_from_db()
    assert client_obj.phone == "+919000000000"
    # PUT must supply the whole resource
    assert api.put(detail, {"first_name": "X"}, format="json").status_code == 400
    # updating own email must not trip the uniqueness check
    assert api.patch(detail, {"email": "asha@example.com"}, format="json").status_code == 200


def test_retrieve_missing_returns_404(api, db):
    assert api.get(f"{URL}9999/").status_code == 404


def test_delete_unused_client(api, client_obj):
    assert api.delete(f"{URL}{client_obj.pk}/").status_code == 204
    assert not Client.objects.exists()


def test_delete_client_with_sessions_is_conflict(api, client_obj, trainer):
    start, end = slot()
    Session.objects.create(client=client_obj, trainer=trainer, start_time=start, end_time=end)
    response = api.delete(f"{URL}{client_obj.pk}/")
    assert response.status_code == 409
    assert Client.objects.filter(pk=client_obj.pk).exists()
