import datetime as dt

import pytest

from apps.trainers.models import Trainer, TrainerAvailability

URL = "/api/v1/trainers/"
AVAIL = "/api/v1/trainer-availability/"


def payload(**overrides):
    data = {"first_name": "Arun", "last_name": "Raj", "email": "arun@example.com", "specialization": "Cardio"}
    data.update(overrides)
    return data


def test_trainer_crud(api, db):
    created = api.post(URL, payload(), format="json")
    assert created.status_code == 201
    detail = f"{URL}{created.data['id']}/"
    assert api.get(detail).status_code == 200
    assert api.patch(detail, {"specialization": "Yoga"}, format="json").data["specialization"] == "Yoga"
    assert api.get(URL, {"search": "yoga"}).data["count"] == 1
    assert api.delete(detail).status_code == 204
    assert not Trainer.objects.exists()


def test_duplicate_trainer_email_rejected(api, trainer):
    assert api.post(URL, payload(email="RAVI@example.com"), format="json").status_code == 400


def test_invalid_trainer_data(api, db):
    assert api.post(URL, payload(email="nope"), format="json").status_code == 400
    assert api.post(URL, payload(first_name=""), format="json").status_code == 400


def test_trainer_with_sessions_cannot_be_deleted(api, session_obj):
    assert api.delete(f"{URL}{session_obj.trainer_id}/").status_code == 409


def test_trainers_require_auth(anon_api, db):
    assert anon_api.get(URL).status_code == 401


@pytest.fixture
def bare_trainer(db):
    return Trainer.objects.create(first_name="Bare", last_name="Trainer", email="bare@example.com")


def avail_payload(trainer, **overrides):
    data = {"trainer": trainer.pk, "weekday": 0, "start_time": "09:00", "end_time": "12:00"}
    data.update(overrides)
    return data


def test_create_and_filter_availability(api, bare_trainer):
    response = api.post(AVAIL, avail_payload(bare_trainer), format="json")
    assert response.status_code == 201
    assert response.data["weekday_display"] == "Monday"
    assert api.post(AVAIL, avail_payload(bare_trainer, weekday=1), format="json").status_code == 201
    assert api.get(AVAIL, {"trainer": bare_trainer.pk, "weekday": 1}).data["count"] == 1


def test_availability_end_must_follow_start(api, bare_trainer):
    response = api.post(AVAIL, avail_payload(bare_trainer, start_time="12:00", end_time="09:00"), format="json")
    assert response.status_code == 400


def test_overlapping_availability_rejected(api, bare_trainer):
    api.post(AVAIL, avail_payload(bare_trainer), format="json")
    assert api.post(AVAIL, avail_payload(bare_trainer, start_time="11:00", end_time="14:00"), format="json").status_code == 400
    # adjacent windows are fine, and so is the same window on another weekday
    assert api.post(AVAIL, avail_payload(bare_trainer, start_time="12:00", end_time="14:00"), format="json").status_code == 201
    assert api.post(AVAIL, avail_payload(bare_trainer, weekday=2), format="json").status_code == 201


def test_invalid_weekday_rejected(api, bare_trainer):
    assert api.post(AVAIL, avail_payload(bare_trainer, weekday=7), format="json").status_code == 400


def test_update_availability_does_not_collide_with_itself(api, bare_trainer):
    window = TrainerAvailability.objects.create(
        trainer=bare_trainer, weekday=0, start_time=dt.time(9), end_time=dt.time(12)
    )
    response = api.patch(f"{AVAIL}{window.pk}/", {"end_time": "13:00"}, format="json")
    assert response.status_code == 200
