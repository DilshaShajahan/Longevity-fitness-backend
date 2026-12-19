import datetime as dt
import threading

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.scheduling.models import Session
from apps.trainers.models import Trainer
from tests.conftest import add_availability
from tests.helpers import session_payload, slot

URL = "/api/v1/sessions/"


def book(api, client, trainer, start, end, **extra):
    return api.post(URL, session_payload(client, trainer, start, end, **extra), format="json")


# ----------------------------------------------------------------- create / retrieve
def test_create_and_retrieve_session(api, client_obj, trainer):
    start, end = slot()
    response = book(api, client_obj, trainer, start, end, notes="First visit")
    assert response.status_code == 201
    assert response.data["status"] == "scheduled"
    assert response.data["client_name"] == "Asha Nair"
    detail = api.get(f"{URL}{response.data['id']}/")
    assert detail.status_code == 200 and detail.data["notes"] == "First visit"


def test_requires_authentication(anon_api, db):
    assert anon_api.get(URL).status_code == 401


def test_retrieve_unknown_session_404(api, db):
    assert api.get(f"{URL}424242/").status_code == 404


def test_sessions_cannot_be_deleted(api, session_obj):
    assert api.delete(f"{URL}{session_obj.pk}/").status_code == 405


# ----------------------------------------------------------------- overlapping bookings
def test_same_trainer_overlap_rejected(api, client_obj, other_client, trainer):
    start, end = slot()
    assert book(api, client_obj, trainer, start, end).status_code == 201
    response = book(api, other_client, trainer, start + dt.timedelta(minutes=30), end + dt.timedelta(minutes=30))
    assert response.status_code == 409
    assert "trainer" in str(response.data["detail"]).lower()
    assert Session.objects.count() == 1


@pytest.mark.parametrize("offset_minutes,length", [(0, 60), (15, 30), (-30, 60), (-15, 120)])
def test_every_kind_of_overlap_is_rejected(api, client_obj, other_client, trainer, offset_minutes, length):
    start, end = slot(hour=10)
    assert book(api, client_obj, trainer, start, end).status_code == 201
    s2 = start + dt.timedelta(minutes=offset_minutes)
    assert book(api, other_client, trainer, s2, s2 + dt.timedelta(minutes=length)).status_code == 409


def test_same_client_cannot_be_double_booked_with_another_trainer(api, client_obj, trainer, other_trainer):
    start, end = slot()
    assert book(api, client_obj, trainer, start, end).status_code == 201
    response = book(api, client_obj, other_trainer, start, end)
    assert response.status_code == 409
    assert "client" in str(response.data["detail"]).lower()


def test_back_to_back_sessions_are_allowed(api, client_obj, other_client, trainer):
    start, end = slot()
    assert book(api, client_obj, trainer, start, end).status_code == 201
    assert book(api, other_client, trainer, end, end + dt.timedelta(hours=1)).status_code == 201
    assert book(api, other_client, trainer, start - dt.timedelta(hours=1), start).status_code == 201


def test_different_trainers_same_time_are_allowed(api, client_obj, other_client, trainer, other_trainer):
    start, end = slot()
    assert book(api, client_obj, trainer, start, end).status_code == 201
    assert book(api, other_client, other_trainer, start, end).status_code == 201


def test_cancelled_session_frees_the_slot(api, client_obj, other_client, trainer):
    start, end = slot()
    first = book(api, client_obj, trainer, start, end)
    assert api.post(f"{URL}{first.data['id']}/cancel/", {"reason": "ill"}, format="json").status_code == 200
    assert book(api, other_client, trainer, start, end).status_code == 201


# ----------------------------------------------------------------- availability
def test_outside_working_hours_rejected(api, client_obj, trainer):
    start, end = slot(hour=23, length=30)  # trainer works 06:00-22:00
    response = book(api, client_obj, trainer, start, end)
    assert response.status_code == 422


def test_session_spanning_midnight_rejected(api, client_obj, trainer):
    start, end = slot(hour=23, minute=30, length=60)
    assert book(api, client_obj, trainer, start, end).status_code == 422


def test_trainer_without_availability_cannot_be_booked(api, client_obj, db):
    bare = Trainer.objects.create(first_name="No", last_name="Hours", email="nohours@example.com")
    start, end = slot()
    assert book(api, client_obj, bare, start, end).status_code == 422


def test_adjacent_availability_windows_are_merged(api, client_obj, db):
    split = Trainer.objects.create(first_name="Split", last_name="Shift", email="split@example.com")
    add_availability(split, windows=((dt.time(9), dt.time(12)), (dt.time(12), dt.time(17))))
    start, end = slot(hour=11, length=120)  # 11:00-13:00 crosses the two windows
    assert book(api, client_obj, split, start, end).status_code == 201


def test_inactive_trainer_or_client_rejected(api, client_obj, trainer):
    start, end = slot()
    trainer.is_active = False
    trainer.save()
    assert book(api, client_obj, trainer, start, end).status_code == 400
    trainer.is_active = True
    trainer.save()
    client_obj.is_active = False
    client_obj.save()
    assert book(api, client_obj, trainer, start, end).status_code == 400


# ----------------------------------------------------------------- invalid data
def test_end_before_start_rejected(api, client_obj, trainer):
    start, end = slot()
    response = book(api, client_obj, trainer, end, start)
    assert response.status_code == 400 and "end_time" in response.data


def test_session_in_the_past_rejected(api, client_obj, trainer):
    start, end = slot(days=-1)
    response = book(api, client_obj, trainer, start, end)
    assert response.status_code == 400 and "start_time" in response.data


@pytest.mark.parametrize("length", [5, 241])
def test_duration_limits(api, client_obj, trainer, length):
    start, end = slot(hour=8, length=length)
    assert book(api, client_obj, trainer, start, end).status_code == 400


def test_missing_and_unknown_references(api, client_obj, trainer):
    start, end = slot()
    assert api.post(URL, {"client": client_obj.pk}, format="json").status_code == 400
    bad = session_payload(client_obj, trainer, start, end)
    bad["trainer"] = 999999
    assert api.post(URL, bad, format="json").status_code == 400
    assert api.post(URL, {**session_payload(client_obj, trainer, start, end), "start_time": "garbage"}, format="json").status_code == 400


# ----------------------------------------------------------------- update / cancel / complete
def test_reschedule_session(api, session_obj):
    start, end = slot(days=4, hour=9)
    response = api.patch(
        f"{URL}{session_obj.pk}/", {"start_time": start.isoformat(), "end_time": end.isoformat()}, format="json"
    )
    assert response.status_code == 200
    session_obj.refresh_from_db()
    assert session_obj.start_time == start


def test_update_notes_only(api, session_obj):
    response = api.patch(f"{URL}{session_obj.pk}/", {"notes": "Bring towel"}, format="json")
    assert response.status_code == 200 and response.data["notes"] == "Bring towel"


def test_session_can_be_rescheduled_within_its_own_slot(api, session_obj):
    """A session must not conflict with itself when its time is nudged."""
    new_end = session_obj.end_time + dt.timedelta(minutes=15)
    assert api.patch(f"{URL}{session_obj.pk}/", {"end_time": new_end.isoformat()}, format="json").status_code == 200


def test_reschedule_into_conflict_rejected_and_unchanged(api, client_obj, other_client, trainer):
    s1, e1 = slot(hour=10)
    s2, e2 = slot(hour=13)
    book(api, client_obj, trainer, s1, e1)
    second = book(api, other_client, trainer, s2, e2)
    response = api.patch(
        f"{URL}{second.data['id']}/",
        {"start_time": (s1 + dt.timedelta(minutes=30)).isoformat(), "end_time": (e1 + dt.timedelta(minutes=30)).isoformat()},
        format="json",
    )
    assert response.status_code == 409
    assert Session.objects.get(pk=second.data["id"]).start_time == s2


def test_cancel_session(api, session_obj):
    response = api.post(f"{URL}{session_obj.pk}/cancel/", {"reason": "Client travelling"}, format="json")
    assert response.status_code == 200
    assert response.data["status"] == "cancelled"
    assert response.data["cancellation_reason"] == "Client travelling"
    assert response.data["cancelled_at"] is not None


def test_cancel_twice_is_conflict(api, session_obj):
    api.post(f"{URL}{session_obj.pk}/cancel/", {}, format="json")
    assert api.post(f"{URL}{session_obj.pk}/cancel/", {}, format="json").status_code == 409


def test_cancelled_session_cannot_be_modified(api, session_obj):
    api.post(f"{URL}{session_obj.pk}/cancel/", {}, format="json")
    assert api.patch(f"{URL}{session_obj.pk}/", {"notes": "x"}, format="json").status_code == 409


def test_complete_requires_session_to_have_started(api, session_obj):
    assert api.post(f"{URL}{session_obj.pk}/complete/").status_code == 409


def test_complete_started_session_then_cannot_cancel(api, client_obj, trainer):
    start = timezone.now() - dt.timedelta(hours=2)
    past = Session.objects.create(client=client_obj, trainer=trainer, start_time=start, end_time=start + dt.timedelta(hours=1))
    response = api.post(f"{URL}{past.pk}/complete/")
    assert response.status_code == 200 and response.data["status"] == "completed"
    assert api.post(f"{URL}{past.pk}/cancel/", {}, format="json").status_code == 409


def test_list_filters(api, client_obj, other_client, trainer, other_trainer):
    s1, e1 = slot(days=2)
    s2, e2 = slot(days=5)
    a = book(api, client_obj, trainer, s1, e1)
    book(api, other_client, other_trainer, s2, e2)
    api.post(f"{URL}{a.data['id']}/cancel/", {}, format="json")
    assert api.get(URL).data["count"] == 2
    assert api.get(URL, {"status": "cancelled"}).data["count"] == 1
    assert api.get(URL, {"trainer": other_trainer.pk}).data["count"] == 1
    assert api.get(URL, {"client": client_obj.pk}).data["count"] == 1
    assert api.get(URL, {"start_from": (s2 - dt.timedelta(hours=1)).isoformat()}).data["count"] == 1


# ----------------------------------------------------------------- database-level guarantees
def test_database_rejects_trainer_overlap_even_when_bypassing_the_api(client_obj, other_client, trainer):
    start, end = slot()
    Session.objects.create(client=client_obj, trainer=trainer, start_time=start, end_time=end)
    with pytest.raises(IntegrityError), transaction.atomic():
        Session.objects.create(
            client=other_client, trainer=trainer,
            start_time=start + dt.timedelta(minutes=30), end_time=end + dt.timedelta(minutes=30),
        )


def test_database_rejects_client_overlap(client_obj, trainer, other_trainer):
    start, end = slot()
    Session.objects.create(client=client_obj, trainer=trainer, start_time=start, end_time=end)
    with pytest.raises(IntegrityError), transaction.atomic():
        Session.objects.create(client=client_obj, trainer=other_trainer, start_time=start, end_time=end)


def test_database_allows_overlap_with_cancelled_and_adjacent(client_obj, other_client, trainer):
    start, end = slot()
    Session.objects.create(
        client=client_obj, trainer=trainer, start_time=start, end_time=end, status=Session.Status.CANCELLED
    )
    Session.objects.create(client=other_client, trainer=trainer, start_time=start, end_time=end)
    Session.objects.create(client=client_obj, trainer=trainer, start_time=end, end_time=end + dt.timedelta(hours=1))


def test_database_rejects_end_before_start(client_obj, trainer):
    start, end = slot()
    with pytest.raises(IntegrityError), transaction.atomic():
        Session.objects.create(client=client_obj, trainer=trainer, start_time=end, end_time=start)


# ----------------------------------------------------------------- concurrency
@pytest.mark.django_db(transaction=True)
def test_concurrent_bookings_for_same_slot_only_one_wins(user, client_obj, other_client, trainer):
    start, end = slot()
    barrier = threading.Barrier(2)
    statuses = []

    def worker(client):
        try:
            api = APIClient()
            api.force_authenticate(user=user)
            barrier.wait(timeout=10)
            statuses.append(book(api, client, trainer, start, end).status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(c,)) for c in (client_obj, other_client)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(statuses) == [201, 409]
    assert Session.objects.filter(trainer=trainer).count() == 1
