from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("medicines", views.MedicineViewSet, basename="medicine")
router.register("batches", views.BatchViewSet, basename="batch")
router.register("transactions", views.StockTransactionViewSet, basename="transaction")

urlpatterns = router.urls
