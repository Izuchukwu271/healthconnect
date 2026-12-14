from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("patients", views.PatientViewSet, basename="patient")
router.register("requests", views.LabRequestViewSet, basename="lab-request")

urlpatterns = [path("summary/", views.SummaryView.as_view())] + router.urls
