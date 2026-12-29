"""
What happens to stock and orders after a Stripe Checkout Session is created.

Stock is reserved when the session is created, so a paid session must not subtract
it again, and a session that is never paid must give it back. CheckoutCart rows are
the record of a reservation: they are deleted when the stock is returned, which
makes returning it safe to repeat.
"""
import logging
from decimal import Decimal

import stripe
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q

from catalog.models import SizeStockPrice
from orders.models import CheckoutCart, Order, OrderItem, OrderSummary
from payments.models import StripeEvent
from payments.utils import sanitize_email

log = logging.getLogger(__name__)


def _money(cents) -> Decimal:
    return (Decimal(int(cents or 0)) / 100).quantize(Decimal("0.01"))


def _change_stock(lines, sign: int) -> None:
    for variant_id, size, quantity in lines:
        changed = SizeStockPrice.objects.filter(
            variant__variant_id=variant_id, size=size
        ).update(quantity=F("quantity") + sign * quantity)
        if not changed:
            log.error("Stock row missing for %s / %s", variant_id, size)


def return_stock(lines) -> None:
    """Give back (variant_id, size, quantity) lines taken by a reservation."""
    with transaction.atomic():
        _change_stock(lines, +1)


def release_reservation(session_id: str) -> None:
    """Return the stock held by an unpaid Checkout Session. Safe to call twice."""
    with transaction.atomic():
        rows = list(CheckoutCart.objects.select_for_update().filter(checkout_session_id=session_id))
        return_stock([(r.variant_id, r.size, r.quantity) for r in rows])
        CheckoutCart.objects.filter(pk__in=[r.pk for r in rows]).delete()


def _lines_from_stripe(session_id: str) -> list[dict]:
    """Order lines for a session that has no snapshot of ours."""
    listing = stripe.checkout.Session.list_line_items(
        session_id, limit=100, expand=["data.price.product"]
    )
    lines = []
    for row in listing["data"]:
        price = row.get("price") or {}
        product = price.get("product") or {}
        meta = {**(product.get("metadata") or {}), **(price.get("metadata") or {})}
        lines.append({
            "product_id": product.get("id") or "",
            "variant_id": meta.get("variantId") or "",
            "size": meta.get("size") or "",
            "color": meta.get("color") or "",
            "quantity": row.get("quantity") or 1,
            "price": _money(price.get("unit_amount")),
        })
    return lines


def _stripe_items_for_display(session) -> list[dict] | None:
    """Per-line tax breakdown for the order page. Cosmetic, so failure is not fatal."""
    keys = ("description", "quantity", "amount_subtotal", "amount_tax", "amount_total")
    try:
        listing = stripe.checkout.Session.list_line_items(
            session["id"], limit=100, expand=["data.taxes"]
        )
    except stripe.error.StripeError:
        log.exception("Could not load Stripe line items for %s", session["id"])
        return None
    items = []
    for row in listing["data"]:
        row = row.to_dict_recursive()
        items.append({"type": "product", **{k: row.get(k) for k in keys}, "taxes": row.get("taxes")})
    shipping = session.get("shipping_cost")
    if shipping:
        items.append({
            "type": "shipping", "description": "Shipping", "quantity": 1,
            **{k: shipping.get(k) or 0 for k in keys[2:]}, "taxes": None,
        })
    return items


def fulfil_checkout(session) -> tuple[Order, bool]:
    """
    Create or complete the order for a finished Checkout Session.

    Must run inside a transaction. Returns the order and whether this call is the
    one that marked it paid, which is when the receipt should go out.
    """
    session_id = session["id"]
    payment_intent = session.get("payment_intent")
    if isinstance(payment_intent, dict):
        payment_intent = payment_intent.get("id")
    payment_intent = payment_intent or session_id

    snapshot = list(CheckoutCart.objects.filter(
        Q(checkout_session_id=session_id) | Q(payment_intent_id=payment_intent)
    ))
    CheckoutCart.objects.filter(
        checkout_session_id=session_id, payment_intent_id__isnull=True
    ).update(payment_intent_id=payment_intent)
    first = snapshot[0] if snapshot else None

    metadata = session.get("metadata") or {}
    customer = session.get("customer_details") or {}
    # Stripe moved shipping_details in API version 2025-03-31; accept both places.
    shipping = (
        session.get("shipping_details")
        or (session.get("collected_information") or {}).get("shipping_details")
        or {}
    )
    address = shipping.get("address") or customer.get("address") or {}

    clerk_user_id = metadata.get("clerk_user_id") or getattr(first, "clerk_user_id", None)
    guest_session_id = metadata.get("guest_session_id") or getattr(first, "guest_session_id", None)
    user = get_user_model().objects.filter(user_id=clerk_user_id).first() if clerk_user_id else None
    buyer = {
        "user": user,
        "clerk_user_id": clerk_user_id,
        "guest_session_id": guest_session_id,
        "user_email": (
            sanitize_email(customer.get("email"))
            or sanitize_email(metadata.get("user_email"))
            or getattr(first, "user_email", None)
        ),
        "first_name": metadata.get("first_name") or getattr(first, "first_name", None),
        "last_name": metadata.get("last_name") or getattr(first, "last_name", None),
    }
    is_guest = first.is_guest if first else not clerk_user_id

    # Amounts and address always come from Stripe: it is what the shopper paid and confirmed.
    from_stripe = {
        "currency": (session.get("currency") or "eur").upper(),
        "total_price": _money(session.get("amount_total")),
        "shipping_cost": _money((session.get("shipping_cost") or {}).get("amount_total")),
        "tax_amount": _money((session.get("total_details") or {}).get("amount_tax")),
        "shipping_name": shipping.get("name") or customer.get("name"),
        "shipping_address_line1": address.get("line1"),
        "shipping_address_line2": address.get("line2"),
        "shipping_city": address.get("city"),
        "shipping_state": address.get("state"),
        "shipping_postal_code": address.get("postal_code"),
        "shipping_country": address.get("country"),
    }

    order, _ = Order.objects.get_or_create(
        payment_intent_id=payment_intent,
        defaults={"is_guest": is_guest, "status": Order.STATUS_PENDING, **buyer, **from_stripe},
    )
    order = Order.objects.select_for_update().get(pk=order.pk)
    for field, value in buyer.items():
        if value and not getattr(order, field):
            setattr(order, field, value)
    for field, value in from_stripe.items():
        if value is not None:
            setattr(order, field, value)

    if not order.items.exists():
        lines = [
            {"product_id": r.product_id, "variant_id": r.variant_id, "size": r.size,
             "color": r.color_name, "quantity": r.quantity, "price": r.price_per_unit}
            for r in snapshot
        ] or _lines_from_stripe(session_id)
        OrderItem.objects.bulk_create(
            OrderItem(order=order, user_email=order.user_email, **line) for line in lines
        )
        OrderSummary.objects.bulk_create(
            OrderSummary(payment_intent_id=payment_intent, is_guest=is_guest,
                         created_at=order.created_at, **buyer, **line)
            for line in lines
        )
        if not snapshot:  # nothing was reserved for this session, so take the stock now
            _change_stock([(li["variant_id"], li["size"], li["quantity"]) for li in lines], -1)
        order.inventory_decremented = True

    display_items = _stripe_items_for_display(session)
    if display_items is not None:
        order.items_json = display_items

    newly_paid = (
        session.get("payment_status") in ("paid", "no_payment_required")
        and order.status == Order.STATUS_PENDING
    )
    if newly_paid:
        order.status = Order.STATUS_PAID
    order.save()

    # Stripe does not guarantee event order: a refund may have arrived before this order existed.
    early_refund = StripeEvent.objects.filter(
        type="charge.refunded", payload__data__object__payment_intent=payment_intent
    ).order_by("-payload__data__object__amount_refunded").first()
    if early_refund and refund_order(early_refund.payload["data"]["object"]):
        order.refresh_from_db()
        newly_paid = False
    return order, newly_paid


def fail_checkout(session) -> None:
    """The session expired, or a delayed payment method (e.g. SEPA) was declined."""
    release_reservation(session["id"])
    payment_intent = session.get("payment_intent")
    if payment_intent:
        Order.objects.filter(
            payment_intent_id=payment_intent, status=Order.STATUS_PENDING
        ).update(status=Order.STATUS_FAILED, inventory_decremented=False)


def refund_order(charge) -> bool:
    """Mark a fully refunded order and restock it if the shop is set up to. True if it did."""
    if int(charge.get("amount_refunded") or 0) < int(charge.get("amount") or 0):
        return False  # a partial refund leaves the order paid
    order = Order.objects.select_for_update().filter(
        payment_intent_id=charge.get("payment_intent")
    ).first()
    if not order or order.status == Order.STATUS_REFUNDED:
        return False
    order.status = Order.STATUS_REFUNDED
    if settings.AUTO_RESTOCK_ON_REFUND and order.inventory_decremented:
        return_stock(list(order.items.values_list("variant_id", "size", "quantity")))
        order.inventory_decremented = False
    order.save(update_fields=["status", "inventory_decremented"])
    return True
