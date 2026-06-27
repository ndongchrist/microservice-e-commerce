from django.urls import path

from .views import ConfirmPaymentView, CreatePaymentIntentView

urlpatterns = [
    path("internal/payments/intents/", CreatePaymentIntentView.as_view(), name="create-intent"),
    path(
        "internal/payments/intents/<str:provider_ref>/confirm/",
        ConfirmPaymentView.as_view(),
        name="confirm-intent",
    ),
]
