from django.urls import path

from .views import (
    CartClearView,
    CartItemDetailView,
    CartItemsView,
    CartView,
    InternalCartClearView,
    InternalCartView,
)

urlpatterns = [
    path("api/cart/", CartView.as_view(), name="cart"),
    path("api/cart/items/", CartItemsView.as_view(), name="cart-items"),
    path("api/cart/items/<int:product_id>/", CartItemDetailView.as_view(), name="cart-item"),
    path("api/cart/clear/", CartClearView.as_view(), name="cart-clear"),
    # Internal (order-service): read / clear a given user's cart.
    path("internal/cart/<int:user_id>/", InternalCartView.as_view(), name="internal-cart"),
    path("internal/cart/<int:user_id>/clear/", InternalCartClearView.as_view(), name="internal-cart-clear"),
]
