from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import OrderViewSet

router = DefaultRouter()
# -> /api/orders/ (list), /api/orders/{pk}/ (retrieve), /api/orders/checkout/ (action)
router.register("orders", OrderViewSet, basename="order")

urlpatterns = [
    path("api/", include(router.urls)),
]
