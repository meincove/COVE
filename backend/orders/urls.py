from django.urls import path

from .views import MyOrdersView, SendOrderReceiptView

urlpatterns = [
    path("orders/mine/", MyOrdersView.as_view(), name="orders-mine"),
    path("send-receipt/", SendOrderReceiptView.as_view(), name="send-order-receipt"),
]
