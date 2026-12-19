import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.assessments.models import Assessment, AssessmentReport
from apps.assessments.tasks import generate_assessment_report

S = AssessmentReport.Status


@pytest.fixture
def assessment(client_obj, trainer):
    return Assessment.objects.create(
        client=client_obj, trainer=trainer, weight_kg=Decimal("70"), height_cm=Decimal("175"),
        body_fat_percentage=Decimal("22.5"), muscle_mass_kg=Decimal("30"), notes="Baseline",
    )


def report_url(a, suffix=""):
    return f"/api/v1/assessments/{a.pk}/report/{suffix}"


def request_report(api, assessment, run, query=""):
    """POST the report request and execute the on_commit hook (i.e. enqueue -> eager Celery run)."""
    with run(execute=True):
        return api.post(report_url(assessment) + query)


def test_report_lifecycle_pending_to_completed(api, assessment, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        response = api.post(report_url(assessment))
    assert response.status_code == 202
    assert response.data["status"] == "pending"
    assert len(callbacks) == 1  # job is only enqueued once the transaction commits
    assert AssessmentReport.objects.get().status == S.PENDING

    callbacks[0]()  # the worker picks it up
    report = AssessmentReport.objects.get()
    assert report.status == S.COMPLETED
    assert report.attempts == 1 and report.started_at and report.completed_at
    assert "Asha Nair" in report.summary
    report.file.open("rb")
    assert report.file.read(5) == b"%PDF-"
    report.file.close()


def test_report_status_and_download(api, assessment, django_capture_on_commit_callbacks):
    request_report(api, assessment, django_capture_on_commit_callbacks)

    status_response = api.get(report_url(assessment))
    assert status_response.status_code == 200 and status_response.data["status"] == "completed"
    assert status_response.data["download_url"].endswith(f"/assessments/{assessment.pk}/report/download/")
    assert api.get(f"/api/v1/assessments/{assessment.pk}/").data["report_status"] == "completed"

    download = api.get(report_url(assessment, "download/"))
    assert download.status_code == 200
    assert download["Content-Type"] == "application/pdf"
    assert "attachment" in download["Content-Disposition"]
    assert b"".join(download.streaming_content).startswith(b"%PDF-")


def test_repeat_request_is_idempotent(api, assessment, django_capture_on_commit_callbacks):
    request_report(api, assessment, django_capture_on_commit_callbacks)
    again = request_report(api, assessment, django_capture_on_commit_callbacks)
    assert again.status_code == 200  # nothing new queued
    assert AssessmentReport.objects.get().attempts == 1


def test_regenerate_replaces_completed_report(api, assessment, django_capture_on_commit_callbacks):
    request_report(api, assessment, django_capture_on_commit_callbacks)
    first_file = AssessmentReport.objects.get().file.name
    response = request_report(api, assessment, django_capture_on_commit_callbacks, "?regenerate=true")
    assert response.status_code == 202
    report = AssessmentReport.objects.get()
    assert report.attempts == 2 and report.status == S.COMPLETED and report.file.name != first_file


def test_failed_generation_is_recorded_and_can_be_retried(
    api, assessment, settings, django_capture_on_commit_callbacks
):
    settings.AI_SUMMARY_GENERATOR = "tests.fakes.FailingGenerator"
    request_report(api, assessment, django_capture_on_commit_callbacks)
    report = AssessmentReport.objects.get()
    assert report.status == S.FAILED
    assert "provider down" in report.error_message
    assert api.get(report_url(assessment)).data["status"] == "failed"
    assert api.get(report_url(assessment, "download/")).status_code == 409

    settings.AI_SUMMARY_GENERATOR = "tests.fakes.FakeGenerator"
    retry = request_report(api, assessment, django_capture_on_commit_callbacks)
    assert retry.status_code == 202
    report.refresh_from_db()
    assert report.status == S.COMPLETED and report.error_message == "" and report.attempts == 2
    assert report.summary == "FAKE SUMMARY for Asha Nair"


def test_report_uses_configured_ai_provider(api, assessment, settings, django_capture_on_commit_callbacks):
    settings.AI_SUMMARY_GENERATOR = "tests.fakes.FakeGenerator"
    request_report(api, assessment, django_capture_on_commit_callbacks)
    assert AssessmentReport.objects.get().summary == "FAKE SUMMARY for Asha Nair"


def test_status_and_download_404_when_no_report_requested(api, assessment):
    assert api.get(report_url(assessment)).status_code == 404
    assert api.get(report_url(assessment, "download/")).status_code == 404


def test_download_409_while_pending(api, assessment):
    AssessmentReport.objects.create(assessment=assessment)
    assert api.get(report_url(assessment, "download/")).status_code == 409


def test_report_endpoints_require_auth(anon_api, assessment):
    assert anon_api.post(report_url(assessment)).status_code == 401
    assert anon_api.get(report_url(assessment, "download/")).status_code == 401


def test_report_for_unknown_assessment_404(api, db):
    assert api.post("/api/v1/assessments/9999/report/").status_code == 404


# ---- task-level behaviour (idempotency / crash recovery) -------------------------------------------
def test_task_skips_unknown_and_non_pending_reports(assessment):
    assert generate_assessment_report(424242) == "skipped"
    report = AssessmentReport.objects.create(assessment=assessment)
    assert generate_assessment_report(report.pk) == "completed"
    assert generate_assessment_report(report.pk) == "skipped"  # duplicate delivery is harmless
    assert AssessmentReport.objects.get().attempts == 1


def test_fresh_processing_report_is_not_stolen(assessment):
    report = AssessmentReport.objects.create(assessment=assessment, status=S.PROCESSING, started_at=timezone.now())
    assert generate_assessment_report(report.pk) == "skipped"
    report.refresh_from_db()
    assert report.status == S.PROCESSING


def test_stale_processing_report_is_reclaimed(assessment):
    report = AssessmentReport.objects.create(
        assessment=assessment, status=S.PROCESSING, started_at=timezone.now() - dt.timedelta(hours=1)
    )
    assert generate_assessment_report(report.pk) == "completed"
    report.refresh_from_db()
    assert report.status == S.COMPLETED
