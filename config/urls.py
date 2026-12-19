from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView, TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from apps.assessments.views import AssessmentViewSet
from apps.clients.views import ClientViewSet
from apps.core.views import HealthView
from apps.devices.views import DeviceReadingViewSet
from apps.scheduling.views import SessionViewSet
from apps.trainers.views import TrainerAvailabilityViewSet, TrainerViewSet

router = DefaultRouter()
router.register("clients", ClientViewSet, basename="client")
router.register("trainers", TrainerViewSet, basename="trainer")
router.register("trainer-availability", TrainerAvailabilityViewSet, basename="trainer-availability")
router.register("sessions", SessionViewSet, basename="session")
router.register("assessments", AssessmentViewSet, basename="assessment")
router.register("device-readings", DeviceReadingViewSet, basename="device-reading")

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="dashboard", permanent=False)),
    path("dashboard/", TemplateView.as_view(template_name="dashboard.html"), name="dashboard"),
    path("admin/", admin.site.urls),
    path("health/", HealthView.as_view(), name="health"),
    path("api/v1/auth/token/", obtain_auth_token, name="api-token"),
    path("api/v1/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
