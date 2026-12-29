from django.urls import path
from .views import stripe_webhook, create_checkout_session, checkout_status

urlpatterns = [
    path("webhook/", stripe_webhook, name="stripe_webhook"),  # standardized path
    path("create-checkout-session/", create_checkout_session, name="create_checkout_session"),
    path("checkout-status/", checkout_status, name="checkout_status"),
]
