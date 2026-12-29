"""
Checkout and webhook tests.

Stripe's network calls are mocked, but webhook payloads are really signed and go
through stripe.Webhook.construct_event, so signature checking is exercised too.
"""
import hashlib
import hmac
import json
import time
import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import stripe
from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from catalog.models import Cart, CartItem, ColorGroup, ProductMasterGroup, SizeStockPrice
from orders.models import CheckoutCart, Order
from payments.models import StripeEvent

WEBHOOK_SECRET = "whsec_unit_test_only"
CHECKOUT_URL = "/api/payments/create-checkout-session/"
WEBHOOK_URL = "/api/payments/webhook/"


@override_settings(
    DEBUG=True,
    SECURE_SSL_REDIRECT=False,
    STRIPE_WEBHOOK_SECRET=WEBHOOK_SECRET,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    EMAIL_HOST_USER="shop@example.com",
)
class PaymentsTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.tee = self.make_variant("TEE-1", "Tee", "40.00", stock=10)
        self.hoodie = self.make_variant("HOOD-1", "Hoodie", "60.00", stock=5)
        self.pants = self.make_variant("PANT-1", "Pants", "80.00", stock=3)

    def make_variant(self, variant_id, name, price, stock, stripe_price_id=None):
        product = ProductMasterGroup.objects.create(
            product_id=f"PG_{variant_id}", name=name, slug=f"pg-{variant_id.lower()}",
            tier="basic", type=name.lower(), material="Cotton", gender="unisex",
            fit="regular", description="", base_price=Decimal(price),
        )
        variant = ColorGroup.objects.create(
            product=product, variant_id=variant_id, color_name="black",
            hex="#000000", slug=variant_id.lower(),
        )
        return SizeStockPrice.objects.create(
            variant=variant, size="M", quantity=stock, price=Decimal(price),
            stripe_price_id=stripe_price_id,
        )

    def stock(self, ssp):
        ssp.refresh_from_db()
        return ssp.quantity

    def checkout(self, items, create=None, key=None, **extra):
        session = SimpleNamespace(
            id="cs_test_1", url="https://checkout.stripe.test/cs_test_1",
            amount_total=1, currency="eur",
        )
        create = create or mock.Mock(return_value=session)
        with mock.patch("stripe.checkout.Session.create", create):
            response = self.client.post(
                CHECKOUT_URL,
                data=json.dumps({"items": items, "guestSessionId": "guest-1", **extra}),
                content_type="application/json",
                headers={"Idempotency-Key": key or str(uuid.uuid4())},
            )
        return response, create

    def webhook(self, event_type, obj, event_id=None, created=None, signed_at=None, line_items=None):
        payload = json.dumps({
            "id": event_id or f"evt_{uuid.uuid4().hex}", "object": "event", "type": event_type,
            "created": int(created or time.time()), "data": {"object": obj},
        })
        ts = int(signed_at or time.time())
        sig = hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
        listing = stripe.ListObject.construct_from({"object": "list", "data": line_items or []}, "k")
        with mock.patch("stripe.checkout.Session.list_line_items", return_value=listing), \
                self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                WEBHOOK_URL, data=payload, content_type="application/json",
                headers={"Stripe-Signature": f"t={ts},v1={sig}"},
            )

    def session_object(self, **over):
        return {
            "id": "cs_test_1", "object": "checkout.session", "payment_intent": "pi_1",
            "payment_status": "paid", "currency": "eur", "amount_total": 18500,
            "metadata": {"guest_session_id": "guest-1"},
            "customer_details": {"email": "ada@example.com", "name": "Ada L"},
            "shipping_details": {"name": "Ada L", "address": {
                "line1": "Teststr. 1", "city": "Aachen", "postal_code": "52062", "country": "DE"}},
            "shipping_cost": {"amount_total": 500, "amount_subtotal": 500, "amount_tax": 0},
            "total_details": {"amount_tax": 2954}, **over,
        }


ONE_OF_EACH = [
    {"variantId": "TEE-1", "size": "M", "quantity": 1},
    {"variantId": "HOOD-1", "size": "M", "quantity": 1},
    {"variantId": "PANT-1", "size": "M", "quantity": 1},
]


class CheckoutTests(PaymentsTestCase):
    def test_every_cart_item_is_charged(self):
        response, create = self.checkout(ONE_OF_EACH)
        self.assertEqual(response.status_code, 200, response.content)
        amounts = [li["price_data"]["unit_amount"] for li in create.call_args.kwargs["line_items"]]
        self.assertEqual(amounts, [4000, 6000, 8000])
        self.assertEqual(CheckoutCart.objects.filter(checkout_session_id="cs_test_1").count(), 3)

    def test_items_with_a_stripe_price_id_are_also_snapshotted(self):
        SizeStockPrice.objects.filter(pk=self.tee.pk).update(stripe_price_id="price_123")
        _, create = self.checkout(ONE_OF_EACH[:1])
        self.assertEqual(create.call_args.kwargs["line_items"][0]["price"], "price_123")
        self.assertEqual(CheckoutCart.objects.count(), 1)

    def test_checkout_from_saved_cart(self):
        cart = Cart.objects.create(cart_id="c1", guest_session_id="guest-1")
        for ssp, qty in ((self.tee, 2), (self.hoodie, 1)):
            CartItem.objects.create(cart=cart, variant=ssp.variant, size="M", quantity=qty)
        _, create = self.checkout([])
        self.assertEqual([li["quantity"] for li in create.call_args.kwargs["line_items"]], [2, 1])

    def test_stock_is_reserved_on_success(self):
        self.checkout(ONE_OF_EACH)
        self.assertEqual([self.stock(s) for s in (self.tee, self.hoodie, self.pants)], [9, 4, 2])

    def test_stock_is_returned_when_stripe_fails(self):
        failing = mock.Mock(side_effect=stripe.error.APIConnectionError("down"))
        response, _ = self.checkout(ONE_OF_EACH, create=failing)
        self.assertEqual(response.status_code, 400)
        self.assertEqual([self.stock(s) for s in (self.tee, self.hoodie, self.pants)], [10, 5, 3])

    def test_no_stock_is_taken_when_a_later_item_is_sold_out(self):
        items = [ONE_OF_EACH[0], {"variantId": "PANT-1", "size": "M", "quantity": 4}]
        response, create = self.checkout(items)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Insufficient stock", response.json()["error"])
        self.assertEqual(self.stock(self.tee), 10)
        create.assert_not_called()

    def test_no_stock_is_taken_when_shipping_input_is_invalid(self):
        response, _ = self.checkout(ONE_OF_EACH, country="Germany")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.stock(self.tee), 10)

    def test_manual_and_automatic_tax_are_never_combined(self):
        for rate, automatic in (("", True), ("txr_1", False)):
            with mock.patch.dict("os.environ", {"STRIPE_TAX_RATE_ID": rate}):
                _, create = self.checkout(ONE_OF_EACH[:1])
            sent = create.call_args.kwargs
            self.assertEqual(sent["automatic_tax"], {"enabled": automatic})
            self.assertEqual("tax_rates" in sent["line_items"][0], not automatic)

    def test_shipping_cannot_be_priced_for_a_nearer_country(self):
        for country, allowed, refused in (("DE", "DE", "FR"), ("FR", "IT", "BR"), ("US", "BR", "DE")):
            _, create = self.checkout(ONE_OF_EACH[:1], country=country)
            countries = create.call_args.kwargs["shipping_address_collection"]["allowed_countries"]
            self.assertIn(allowed, countries)
            self.assertNotIn(refused, countries)

    def test_the_browser_cannot_lower_the_shipping_weight(self):
        _, create = self.checkout([{**ONE_OF_EACH[0], "quantity": 5}], totalWeightGrams=0)
        standard = create.call_args.kwargs["shipping_options"][0]["shipping_rate_data"]
        self.assertEqual(standard["fixed_amount"]["amount"], 1200)

    def test_simultaneous_requests_for_one_session_reserve_once(self):
        """Same Stripe session both times, and no cached reply: what a second worker sees."""
        for _ in range(2):
            response, _ = self.checkout(ONE_OF_EACH, key="same")
            self.assertEqual(response.status_code, 200)
            cache.clear()
        self.assertEqual(self.stock(self.tee), 9)
        self.webhook("checkout.session.completed", self.session_object())
        self.assertEqual(Order.objects.get().items.count(), 3)

    def test_the_same_line_twice_is_merged(self):
        _, create = self.checkout([ONE_OF_EACH[0], ONE_OF_EACH[0]])
        self.assertEqual([li["quantity"] for li in create.call_args.kwargs["line_items"]], [2])
        self.assertEqual(self.stock(self.tee), 8)

    def test_a_reused_key_does_not_reveal_someone_elses_checkout(self):
        self.checkout(ONE_OF_EACH[:1], key="k")
        _, create = self.checkout(ONE_OF_EACH[:1], key="k", guestSessionId="guest-2")
        create.assert_called_once()

    def test_checkout_status(self):
        def get(session_id, **stripe_reply):
            with mock.patch("stripe.checkout.Session.retrieve", **stripe_reply):
                return self.client.get("/api/payments/checkout-status/", {"session_id": session_id})

        paid = SimpleNamespace(status="complete", payment_status="paid", customer_details={"email": "ada@example.com"})
        self.assertEqual(get("cs_1", return_value=paid).json(), {"status": "complete", "paymentStatus": "paid"})
        self.assertEqual(get("pi_1", return_value=paid).status_code, 400)
        unknown = stripe.error.InvalidRequestError("No such session", "id")
        self.assertEqual(get("cs_x", side_effect=unknown).status_code, 404)
        self.assertEqual(get("cs_1", side_effect=stripe.error.APIConnectionError("down")).status_code, 502)

    def test_adding_twice_fills_one_cart_and_checkout_uses_it(self):
        for variant in ("TEE-1", "HOOD-1"):
            self.client.post("/tools/cart.add", {"variantId": variant, "size": "M", "guestSessionId": "guest-1"},
                             content_type="application/json")
        self.assertEqual(Cart.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Cart.objects.create(cart_id="second", guest_session_id="guest-1")
        cart = self.client.get("/tools/cart.get", {"guestSessionId": "guest-1"}).json()
        self.assertEqual([i["variantId"] for i in cart["items"]], ["TEE-1", "HOOD-1"])
        _, create = self.checkout([])
        self.assertEqual(len(create.call_args.kwargs["line_items"]), 2)

    def test_a_cart_id_alone_does_not_open_an_accounts_cart(self):
        cart = Cart.objects.create(cart_id="known", clerk_user_id="user_ada")
        body = {"cartId": "known", "variantId": "TEE-1", "size": "M", "quantity": 2}
        for path in ("add", "update"):
            self.client.post(f"/tools/cart.{path}", body, content_type="application/json")
        self.assertEqual(cart.items.count(), 0)


class WebhookTests(PaymentsTestCase):
    @override_settings(AUTO_RESTOCK_ON_REFUND=True)
    def test_refund_that_arrives_before_the_order_still_counts(self):
        self.checkout(ONE_OF_EACH)
        self.webhook("charge.refunded", {
            "id": "ch_1", "object": "charge", "payment_intent": "pi_1", "amount": 18500, "amount_refunded": 18500})
        self.webhook("checkout.session.completed", self.session_object())
        self.assertEqual(Order.objects.get().status, Order.STATUS_REFUNDED)
        self.assertEqual(self.stock(self.tee), 10)
        self.assertEqual(mail.outbox, [])

    def test_paid_checkout_creates_a_complete_order(self):
        self.checkout(ONE_OF_EACH)
        response = self.webhook("checkout.session.completed", self.session_object())
        self.assertEqual(response.status_code, 200, response.content)
        order = Order.objects.get()
        self.assertEqual(order.status, Order.STATUS_PAID)
        self.assertEqual(sorted(order.items.values_list("variant_id", flat=True)), ["HOOD-1", "PANT-1", "TEE-1"])
        self.assertEqual((order.total_price, order.shipping_cost, order.tax_amount),
                         (Decimal("185.00"), Decimal("5.00"), Decimal("29.54")))
        self.assertEqual((order.shipping_city, order.shipping_country), ("Aachen", "DE"))
        self.assertEqual(order.user_email, "ada@example.com")
        self.assertEqual([m.to for m in mail.outbox], [["ada@example.com"]])

    def test_unsent_receipt_is_not_marked_as_sent(self):
        self.checkout(ONE_OF_EACH)
        with mock.patch("payments.views.EmailMultiAlternatives.send", side_effect=TimeoutError), self.assertLogs("", "ERROR"):
            response = self.webhook("checkout.session.completed", self.session_object())
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(Order.objects.get().receipt_emailed)

    def test_stock_is_subtracted_once_across_checkout_and_webhook(self):
        self.checkout(ONE_OF_EACH)
        self.webhook("checkout.session.completed", self.session_object())
        self.assertEqual([self.stock(s) for s in (self.tee, self.hoodie, self.pants)], [9, 4, 2])
        self.assertTrue(Order.objects.get().inventory_decremented)

    def test_newer_stripe_api_shipping_location(self):
        self.checkout(ONE_OF_EACH[:1])
        obj = self.session_object()
        obj["collected_information"] = {"shipping_details": obj.pop("shipping_details")}
        self.webhook("checkout.session.completed", obj)
        self.assertEqual(Order.objects.get().shipping_city, "Aachen")

    def test_duplicate_event_is_ignored(self):
        self.checkout(ONE_OF_EACH)
        for _ in range(2):
            response = self.webhook("checkout.session.completed", self.session_object(), event_id="evt_same")
        self.assertTrue(response.json()["duplicate"])
        self.assertEqual(Order.objects.get().items.count(), 3)
        self.assertEqual(len(mail.outbox), 1)

    def test_failed_processing_can_be_retried_by_stripe(self):
        self.checkout(ONE_OF_EACH)
        with mock.patch("payments.fulfilment.OrderItem.objects.bulk_create", side_effect=RuntimeError("db blip")):
            first = self.webhook("checkout.session.completed", self.session_object(), event_id="evt_retry")
        self.assertEqual(first.status_code, 500)
        self.assertEqual((Order.objects.count(), StripeEvent.objects.count()), (0, 0))
        second = self.webhook("checkout.session.completed", self.session_object(), event_id="evt_retry")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Order.objects.get().items.count(), 3)

    def test_late_retry_with_a_fresh_signature_is_accepted(self):
        self.checkout(ONE_OF_EACH)
        response = self.webhook("checkout.session.completed", self.session_object(), created=time.time() - 7200)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Order.objects.count(), 1)

    def test_replayed_old_signature_is_rejected(self):
        response = self.webhook("checkout.session.completed", self.session_object(), signed_at=time.time() - 7200)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_expired_checkout_returns_stock_once(self):
        self.checkout(ONE_OF_EACH)
        for _ in range(2):
            self.webhook("checkout.session.expired", self.session_object(payment_status="unpaid"))
        self.assertEqual([self.stock(s) for s in (self.tee, self.hoodie, self.pants)], [10, 5, 3])

    def test_delayed_payment_is_only_marked_paid_when_money_arrives(self):
        self.checkout(ONE_OF_EACH)
        self.webhook("checkout.session.completed", self.session_object(payment_status="unpaid"))
        self.assertEqual(Order.objects.get().status, Order.STATUS_PENDING)
        self.assertEqual(mail.outbox, [])
        self.webhook("checkout.session.async_payment_succeeded", self.session_object())
        order = Order.objects.get()
        self.assertEqual((order.status, order.items.count()), (Order.STATUS_PAID, 3))
        self.assertEqual(len(mail.outbox), 1)

    def test_failed_delayed_payment_fails_the_order_and_returns_stock(self):
        self.checkout(ONE_OF_EACH)
        self.webhook("checkout.session.completed", self.session_object(payment_status="unpaid"))
        self.webhook("checkout.session.async_payment_failed", self.session_object(payment_status="unpaid"))
        self.assertEqual(Order.objects.get().status, Order.STATUS_FAILED)
        self.assertEqual(self.stock(self.tee), 10)

    def test_session_without_snapshot_uses_stripe_line_items(self):
        line = {"quantity": 2, "description": "Tee", "price": {
            "unit_amount": 4000,
            "product": {"id": "prod_1", "metadata": {"variantId": "TEE-1", "size": "M"}}}}
        self.webhook("checkout.session.completed", self.session_object(), line_items=[line])
        item = Order.objects.get().items.get()
        self.assertEqual((item.variant_id, item.quantity, item.price), ("TEE-1", 2, Decimal("40.00")))
        self.assertEqual(self.stock(self.tee), 8)

    @override_settings(AUTO_RESTOCK_ON_REFUND=True)
    def test_only_a_full_refund_restocks_and_marks_refunded(self):
        self.checkout(ONE_OF_EACH)
        self.webhook("checkout.session.completed", self.session_object())
        charge = {"id": "ch_1", "object": "charge", "payment_intent": "pi_1", "amount": 18500}
        self.webhook("charge.refunded", {**charge, "amount_refunded": 500})
        self.assertEqual((Order.objects.get().status, self.stock(self.tee)), (Order.STATUS_PAID, 9))
        self.webhook("charge.refunded", {**charge, "amount_refunded": 18500})
        self.assertEqual((Order.objects.get().status, self.stock(self.tee)), (Order.STATUS_REFUNDED, 10))
