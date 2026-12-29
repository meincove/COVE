import logging

from rest_framework import permissions, status, throttling
from rest_framework.exceptions import NotAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from utils.clerk import ClerkAuthentication

from .models import Order
from .serializers import OrderSerializer

logger = logging.getLogger(__name__)

MAX_ORDERS = 20


def _orders_visible_to(request, payment_intent_id=None):
    """
    The only place that decides who may see an order. There are two kinds of proof:
    the unguessable payment reference of one order (what a guest has after paying), or a
    verified sign-in token. User IDs and emails in a request prove nothing.
    """
    if payment_intent_id:
        return Order.objects.filter(payment_intent_id=payment_intent_id)
    if request.user and request.user.is_authenticated:
        return Order.objects.filter(clerk_user_id=request.user.id)
    return Order.objects.none()


class MyOrdersView(APIView):
    """
    GET /api/orders/mine/                      the signed-in shopper's orders (Bearer token)
    GET /api/orders/mine/?paymentIntentId=...  that one order
    GET /api/orders/mine/?guestSessionId=...   always [], because guests have no history
    """
    authentication_classes = [ClerkAuthentication]
    permission_classes = [permissions.AllowAny]
    throttle_classes = [throttling.ScopedRateThrottle]
    throttle_scope = "orders_mine"

    def get(self, request):
        params = request.query_params
        payment_intent_id = params.get("paymentIntentId")
        signed_in = request.user and request.user.is_authenticated
        if not (signed_in or payment_intent_id or params.get("guestSessionId")):
            raise NotAuthenticated("Sign in to see your orders.")
        try:
            limit = min(max(int(params.get("limit", MAX_ORDERS)), 1), MAX_ORDERS)
        except ValueError:
            limit = MAX_ORDERS
        orders = _orders_visible_to(request, payment_intent_id).order_by("-created_at")
        return Response(OrderSerializer(orders.prefetch_related("items")[:limit], many=True).data)


class SendOrderReceiptView(APIView):
    """
    POST /api/send-receipt/  {"orderId": 123, "forceResend": false, "paymentIntentId": "pi_..."}

    Needs a Bearer token from the order's owner, or the order's paymentIntentId.
    """
    authentication_classes = [ClerkAuthentication]
    permission_classes = [permissions.AllowAny]
    throttle_classes = [throttling.ScopedRateThrottle]
    throttle_scope = "order_email"

    def post(self, request):
        order_id = request.data.get("orderId")
        force_resend = request.data.get("forceResend") is True
        if not str(order_id or "").isdecimal():
            return Response({"error": "orderId is required"}, status=status.HTTP_400_BAD_REQUEST)

        order = _orders_visible_to(request, request.data.get("paymentIntentId")).filter(pk=order_id).first()
        if not order:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

        from payments.views import _send_order_receipt
        already_sent = order.receipt_emailed
        try:
            _send_order_receipt(order.id, resend=force_resend)
        except Exception:
            logger.exception("Failed to send receipt for order %s", order.id)
            return Response({"error": "Failed to send receipt"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        order.refresh_from_db()
        return Response({"ok": True, "data": {
            "orderId": order.id,
            "sent": order.receipt_emailed,
            "alreadySent": already_sent and not force_resend,
            "sentTo": order.user_email or "unknown",
        }})
