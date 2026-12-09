from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("recalls", views.RecallNoticeViewSet, basename="recall")
router.register("actions", views.RecallActionViewSet, basename="recall-action")

urlpatterns = router.urls
