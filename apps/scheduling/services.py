"""Booking business rules.

Concurrency strategy (defence in depth):

1. Application checks inside ``transaction.atomic()`` give clear error messages.
2. The trainer and client rows are locked with ``SELECT ... FOR UPDATE`` (always trainer first,
   then client, so lock order is consistent and cannot deadlock) which serialises competing
   bookings for the same person.
3. PostgreSQL exclusion constraints (see ``Session.Meta``) are the final guarantee: even if
   something bypasses this module, an overlapping row can never be committed.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.clients.models import Client
from apps.core.exceptions import ConflictError
from apps.trainers.models import Trainer, TrainerAvailability

from .exceptions import BookingConflict, TrainerUnavailable
from .models import Session

EXCLUSION_VIOLATION_SQLSTATE = "23P01"


def _lock_participants(trainer_id: int, client_id: int) -> tuple[Trainer, Client]:
    trainer = Trainer.objects.select_for_update().get(pk=trainer_id)
    client = Client.objects.select_for_update().get(pk=client_id)
    return trainer, client


def _ensure_active(trainer: Trainer, client: Client) -> None:
    if not trainer.is_active:
        raise TrainerUnavailable("The trainer is inactive and cannot be booked.")
    if not client.is_active:
        raise TrainerUnavailable("The client is inactive and cannot be booked.")


def _ensure_within_availability(trainer: Trainer, start: datetime, end: datetime) -> None:
    """The whole session must be covered by the trainer's working windows for that local day."""
    local_start, local_end = timezone.localtime(start), timezone.localtime(end)
    if local_start.date() != local_end.date():
        raise TrainerUnavailable("A session must start and end on the same day.")

    windows = TrainerAvailability.objects.filter(trainer=trainer, weekday=local_start.weekday()).order_by("start_time")
    merged: list[list[time]] = []
    for window in windows:  # merge touching/overlapping windows (09-12 + 12-17 => 09-17)
        if merged and window.start_time <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], window.end_time)
        else:
            merged.append([window.start_time, window.end_time])

    if not any(s <= local_start.time() and local_end.time() <= e for s, e in merged):
        raise TrainerUnavailable("The trainer is not working during the requested time.")


def _ensure_no_overlap(trainer_id: int, client_id: int, start: datetime, end: datetime, exclude_pk=None) -> None:
    qs = Session.objects.filter(
        status__in=Session.ACTIVE_STATUSES, start_time__lt=end, end_time__gt=start
    ).filter(Q(trainer_id=trainer_id) | Q(client_id=client_id))
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    clash = qs.first()
    if clash is None:
        return
    if clash.trainer_id == trainer_id:
        raise BookingConflict("The trainer already has a session that overlaps this time slot.")
    raise BookingConflict("The client already has a session that overlaps this time slot.")


def _translate_integrity_error(exc: IntegrityError) -> None:
    if getattr(exc.__cause__, "sqlstate", None) == EXCLUSION_VIOLATION_SQLSTATE:
        raise BookingConflict() from exc
    raise exc


def create_session(*, client: Client, trainer: Trainer, start_time: datetime, end_time: datetime, notes: str = "") -> Session:
    try:
        with transaction.atomic():
            locked_trainer, locked_client = _lock_participants(trainer.pk, client.pk)
            _ensure_active(locked_trainer, locked_client)
            _ensure_within_availability(locked_trainer, start_time, end_time)
            _ensure_no_overlap(trainer.pk, client.pk, start_time, end_time)
            return Session.objects.create(
                client=locked_client, trainer=locked_trainer, start_time=start_time, end_time=end_time, notes=notes
            )
    except IntegrityError as exc:  # raced past the checks; the DB constraint caught it
        _translate_integrity_error(exc)


def update_session(session: Session, changes: dict) -> Session:
    """Apply a (re)schedule / notes change to a SCHEDULED session, re-validating when needed."""
    try:
        with transaction.atomic():
            session = Session.objects.select_for_update().get(pk=session.pk)
            if session.status != Session.Status.SCHEDULED:
                raise ConflictError(f"Only scheduled sessions can be modified (this one is {session.status}).")

            schedule_fields = ("client", "trainer", "start_time", "end_time")
            schedule_changed = any(
                key in changes and changes[key] != getattr(session, key) for key in schedule_fields
            )
            for key, value in changes.items():
                setattr(session, key, value)

            if schedule_changed:
                trainer, client = _lock_participants(session.trainer_id, session.client_id)
                _ensure_active(trainer, client)
                _ensure_within_availability(trainer, session.start_time, session.end_time)
                _ensure_no_overlap(
                    session.trainer_id, session.client_id, session.start_time, session.end_time, exclude_pk=session.pk
                )
            session.save()
            return session
    except IntegrityError as exc:
        _translate_integrity_error(exc)


def cancel_session(session: Session, reason: str = "") -> Session:
    with transaction.atomic():
        session = Session.objects.select_for_update().get(pk=session.pk)
        if session.status == Session.Status.CANCELLED:
            raise ConflictError("The session is already cancelled.")
        if session.status == Session.Status.COMPLETED:
            raise ConflictError("A completed session cannot be cancelled.")
        session.status = Session.Status.CANCELLED
        session.cancelled_at = timezone.now()
        session.cancellation_reason = reason
        session.save()
        return session


def complete_session(session: Session) -> Session:
    with transaction.atomic():
        session = Session.objects.select_for_update().get(pk=session.pk)
        if session.status != Session.Status.SCHEDULED:
            raise ConflictError(f"Only scheduled sessions can be completed (this one is {session.status}).")
        if session.start_time > timezone.now():
            raise ConflictError("A session cannot be completed before it has started.")
        session.status = Session.Status.COMPLETED
        session.save()
        return session
