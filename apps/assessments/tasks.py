"""Background report generation.

State machine:  PENDING -> PROCESSING -> COMPLETED | FAILED   (FAILED -> PENDING on retry)

The task is idempotent: it atomically *claims* the report (PENDING -> PROCESSING under a row lock),
so duplicate deliveries (acks_late / redelivery) cannot generate two PDFs. A report stuck in
PROCESSING for longer than ``REPORT_STALE_AFTER_SECONDS`` (e.g. a crashed worker) can be re-claimed.
"""
from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.ai.factory import get_summary_generator

from .models import Assessment, AssessmentReport
from .pdf import build_report_pdf
from .reporting import snapshot_from_assessment

logger = logging.getLogger(__name__)


def _claim_report(report_id: int) -> AssessmentReport | None:
    with transaction.atomic():
        try:
            report = AssessmentReport.objects.select_for_update().get(pk=report_id)
        except AssessmentReport.DoesNotExist:
            logger.warning("Report %s no longer exists; skipping.", report_id)
            return None

        stale_before = timezone.now() - timedelta(seconds=settings.REPORT_STALE_AFTER_SECONDS)
        stale = (
            report.status == AssessmentReport.Status.PROCESSING
            and report.started_at is not None
            and report.started_at < stale_before
        )
        if report.status != AssessmentReport.Status.PENDING and not stale:
            logger.info("Report %s is %s; nothing to do.", report_id, report.status)
            return None

        report.status = AssessmentReport.Status.PROCESSING
        report.started_at = timezone.now()
        report.attempts += 1
        report.error_message = ""
        report.save()
        return report


def _render(report: AssessmentReport) -> None:
    assessment = Assessment.objects.select_related("client", "trainer").get(pk=report.assessment_id)
    snapshot = snapshot_from_assessment(assessment)
    summary = get_summary_generator().generate_summary(snapshot)
    now = timezone.now()
    pdf_bytes = build_report_pdf(snapshot, summary, generated_at=timezone.localtime(now))

    if report.file:
        report.file.delete(save=False)  # replace the previous version when regenerating
    report.file.save(f"assessment-{assessment.pk}-{uuid.uuid4().hex}.pdf", ContentFile(pdf_bytes), save=False)
    report.summary = summary
    report.status = AssessmentReport.Status.COMPLETED
    report.completed_at = now
    report.error_message = ""
    report.save()


@shared_task(name="assessments.generate_report")
def generate_assessment_report(report_id: int) -> str:
    report = _claim_report(report_id)
    if report is None:
        return "skipped"
    try:
        _render(report)
    except Exception as exc:  # noqa: BLE001 - record any failure on the report
        logger.exception("Report %s failed", report_id)
        AssessmentReport.objects.filter(pk=report_id).update(
            status=AssessmentReport.Status.FAILED,
            error_message=f"{type(exc).__name__}: {exc}"[:1000],
            completed_at=timezone.now(),
            updated_at=timezone.now(),
        )
        return "failed"
    return "completed"
