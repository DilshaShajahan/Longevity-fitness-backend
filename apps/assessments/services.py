from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from .models import Assessment, AssessmentReport
from .tasks import generate_assessment_report


def request_report(assessment: Assessment, *, regenerate: bool = False) -> tuple[AssessmentReport, bool]:
    """Create/re-queue the assessment's report. Returns ``(report, queued)``.

    - no report yet            -> create PENDING and enqueue
    - FAILED                   -> reset to PENDING and enqueue (retry)
    - COMPLETED + regenerate   -> reset to PENDING and enqueue
    - PENDING/PROCESSING/COMPLETED otherwise -> returned unchanged (idempotent)

    The job is enqueued with ``transaction.on_commit`` so the worker can never run before the row is visible.
    """
    with transaction.atomic():
        report, created = AssessmentReport.objects.select_for_update().get_or_create(assessment=assessment)
        Status = AssessmentReport.Status
        should_queue = created or report.status == Status.FAILED or (regenerate and report.status == Status.COMPLETED)
        if should_queue:
            if not created:
                report.status = Status.PENDING
                report.error_message = ""
                report.started_at = None
                report.completed_at = None
                report.updated_at = timezone.now()
                report.save()
            transaction.on_commit(lambda pk=report.pk: generate_assessment_report.delay(pk))
        return report, should_queue
