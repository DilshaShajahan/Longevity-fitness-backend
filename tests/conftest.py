import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.clients.models import Client
from apps.scheduling.models import Session
from apps.trainers.models import Trainer, TrainerAvailability
from tests.helpers import slot


def add_availability(trainer, windows=((dt.time(6, 0), dt.time(22, 0)),)):
    for weekday in range(7):
        for start, end in windows:
            TrainerAvailability.objects.create(trainer=trainer, weekday=weekday, start_time=start, end_time=end)


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="staff", password="not-a-real-password")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def anon_api():
    return APIClient()


@pytest.fixture
def client_obj(db):
    return Client.objects.create(
        first_name="Asha", last_name="Nair", email="asha@example.com", phone="+919876543210",
        date_of_birth=dt.date(1990, 5, 17), gender="female",
    )


@pytest.fixture
def other_client(db):
    return Client.objects.create(
        first_name="Vikram", last_name="Menon", email="vikram@example.com",
        date_of_birth=dt.date(1985, 1, 2), gender="male",
    )


@pytest.fixture
def trainer(db):
    t = Trainer.objects.create(first_name="Ravi", last_name="Kumar", email="ravi@example.com", specialization="Strength")
    add_availability(t)
    return t


@pytest.fixture
def other_trainer(db):
    t = Trainer.objects.create(first_name="Meera", last_name="Das", email="meera@example.com", specialization="Mobility")
    add_availability(t)
    return t


@pytest.fixture
def session_obj(client_obj, trainer):
    start, end = slot(days=2, hour=15)
    return Session.objects.create(client=client_obj, trainer=trainer, start_time=start, end_time=end)
