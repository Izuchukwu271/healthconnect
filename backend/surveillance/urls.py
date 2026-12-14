from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("diseases", views.DiseaseViewSet, basename="disease")
router.register("thresholds", views.ThresholdViewSet, basename="threshold")
router.register("reports", views.ReportViewSet, basename="disease-report")
router.register("alerts", views.AlertViewSet, basename="surveillance-alert")

urlpatterns = [
    path("summary/", views.SummaryView.as_view()),
    path("summary/pdf/", views.SummaryPdfView.as_view()),
] + router.urls
