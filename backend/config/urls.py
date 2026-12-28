from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("core.urls")),
    path("api/v1/inventory/", include("inventory.urls")),
    path("api/v1/safety/", include("safety.urls")),
    path("api/v1/patients/", include("patients.urls")),
    path("api/v1/surveillance/", include("surveillance.urls")),
    path("api/v1/billing/", include("billing.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]
