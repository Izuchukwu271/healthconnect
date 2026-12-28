from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
    path("api/inventory/", include("inventory.urls")),
    path("api/safety/", include("safety.urls")),
    path("api/patients/", include("patients.urls")),
    path("api/surveillance/", include("surveillance.urls")),
    path("api/billing/", include("billing.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]
