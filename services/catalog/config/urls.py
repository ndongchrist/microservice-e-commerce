"""
Root URL configuration shared by every stateful service.

Why: each service exposes the same operational surface — a health probe and
auto-generated OpenAPI docs — so the gateway, the demo script, and curious
viewers always find them in the same place.
"""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", include("health.urls")),
    # catalog-service API (public browsing, admin CRUD, internal stock).
    path("", include("catalog.urls")),
    # OpenAPI 3 schema + Swagger UI, per service.
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="docs",
    ),
]
