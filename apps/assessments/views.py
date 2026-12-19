from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.core.exceptions import ConflictError

from . import services
from .filters import AssessmentFilter
from .models import Assessment, AssessmentReport
from .serializers import AssessmentSerializer, ReportSerializer


class AssessmentViewSet(viewsets.ModelViewSet):
    """Fitness assessments. BMI is calculated server-side from weight and height."""

    queryset = Assessment.objects.select_related("client", "trainer", "report")
    serializer_class = AssessmentSerializer
    filterset_class = AssessmentFilter
    ordering_fields = ["assessed_at", "created_at", "bmi"]
    search_fields = ["client__first_name", "client__last_name", "notes"]

    def _get_report(self, assessment) -> AssessmentReport:
        try:
            return assessment.report
        except AssessmentReport.DoesNotExist:
            raise NotFound("No report has been requested for this assessment.") from None

    @extend_schema(methods=["GET"], responses={200: ReportSerializer, 404: OpenApiResponse(description="No report requested")})
    @extend_schema(
        methods=["POST"],
        request=None,
        parameters=[OpenApiParameter("regenerate", OpenApiTypes.BOOL, description="Rebuild an already completed report")],
        responses={
            202: OpenApiResponse(ReportSerializer, description="Report queued for background generation"),
            200: OpenApiResponse(ReportSerializer, description="Report already pending/processing/completed"),
        },
    )
    @action(detail=True, methods=["get", "post"], url_path="report", url_name="report")
    def report(self, request, pk=None):
        """GET the report status, or POST to request (asynchronous) PDF generation."""
        assessment = self.get_object()
        if request.method == "GET":
            return Response(ReportSerializer(self._get_report(assessment), context={"request": request}).data)

        regenerate = request.query_params.get("regenerate", "").lower() in ("1", "true", "yes")
        report, queued = services.request_report(assessment, regenerate=regenerate)
        return Response(
            ReportSerializer(report, context={"request": request}).data,
            status=status.HTTP_202_ACCEPTED if queued else status.HTTP_200_OK,
        )

    @extend_schema(
        responses={
            (200, "application/pdf"): OpenApiTypes.BINARY,
            404: OpenApiResponse(description="No report requested"),
            409: OpenApiResponse(description="Report not ready (pending, processing or failed)"),
        }
    )
    @action(detail=True, methods=["get"], url_path="report/download", url_name="report-download")
    def report_download(self, request, pk=None):
        """Download the generated PDF (only when the report status is `completed`)."""
        report = self._get_report(self.get_object())
        if report.status != AssessmentReport.Status.COMPLETED or not report.file:
            raise ConflictError(f"The report is not ready (status: {report.status}).")
        return FileResponse(
            report.file.open("rb"),
            as_attachment=True,
            filename=f"fitness-assessment-{report.assessment_id}.pdf",
            content_type="application/pdf",
        )
