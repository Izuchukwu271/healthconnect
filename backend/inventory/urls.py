from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("medicines", views.MedicineViewSet, basename="medicine")
router.register("batches", views.BatchViewSet, basename="batch")
router.register("transactions", views.StockTransactionViewSet, basename="transaction")

from django.urls import path

urlpatterns = [
    path("alerts/", views.AlertsView.as_view()),
    path("settings/", views.InventorySettingsView.as_view()),
    path("availability/", views.AvailabilityView.as_view()),
] + router.urls
