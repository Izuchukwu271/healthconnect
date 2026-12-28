from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("tests", views.LabTestViewSet, basename="lab-test")
router.register("bills", views.BillViewSet, basename="bill")
router.register("payments", views.PaymentViewSet, basename="payment")

urlpatterns = [
    path("summary/", views.SummaryView.as_view()),
    path("webhooks/notchpay/", views.NotchPayWebhookView.as_view()),
] + router.urls
