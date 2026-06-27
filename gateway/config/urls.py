"""
Gateway URL configuration.

/health/ is served locally; everything else falls through to the reverse proxy,
which decides whether the path is routable, what auth it needs, and which
downstream service handles it.
"""
from django.urls import include, path, re_path

from proxy.views import ProxyView

urlpatterns = [
    path("health/", include("health.urls")),
    # Catch-all — must be last.
    re_path(r"^.*$", ProxyView.as_view()),
]
