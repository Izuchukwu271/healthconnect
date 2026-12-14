from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import notifications, views

urlpatterns = [
    path("facilities/register/", views.RegisterFacilityView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("me/", views.MeView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("security-events/", views.SecurityEventListView.as_view()),
    path("facility/", views.FacilityProfileView.as_view()),
    path("users/", views.UserListCreateView.as_view()),
    path("audit-logs/", views.AuditLogListView.as_view()),
    path("notifications/", notifications.NotificationListView.as_view()),
    path("notifications/<int:pk>/read/", notifications.MarkReadView.as_view()),
]
