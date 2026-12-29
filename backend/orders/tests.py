"""Who can read orders. Tokens are really signed; only the JWKS download is faked."""
import json
import time
from unittest import mock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.cache import cache
from django.test import TestCase, override_settings

from catalog.models import Brand, Cart, ProductMasterGroup
from orders.models import Order
from utils import clerk

DOMAIN = "clerk.cove.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(user="user_ada", key=KEY, kid="k1", **claims):
    now = int(time.time())
    body = {"sub": user, "iss": f"https://{DOMAIN}", "iat": now, "exp": now + 60,
            "azp": "https://cove.test", **claims}
    return jwt.encode({k: v for k, v in body.items() if v is not None}, key, "RS256", headers={"kid": kid})


@override_settings(CLERK_FRONTEND_API=DOMAIN, CORS_ALLOWED_ORIGINS=["https://cove.test"], SECURE_SSL_REDIRECT=False)
class SignedInTestCase(TestCase):
    def setUp(self):
        cache.clear()
        clerk.reset_key_cache()
        jwk = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "k1"}
        jwks = mock.Mock(**{"json.return_value": {"keys": [jwk]}})
        patcher = mock.patch("utils.clerk.requests.get", return_value=jwks)
        self.jwks_get = patcher.start()
        self.addCleanup(patcher.stop)


class OrderAccessTests(SignedInTestCase):
    def setUp(self):
        super().setUp()
        self.ada = self.order("user_ada", "pi_ada")
        self.bob = self.order("user_bob", "pi_bob")

    def order(self, user, payment_intent):
        return Order.objects.create(clerk_user_id=user, payment_intent_id=payment_intent, total_price=10,
                                    user_email=f"{user}@example.com", receipt_emailed=True)

    def mine(self, auth=None, **params):
        headers = {"Authorization": f"Bearer {auth}"} if auth else {}
        return self.client.get("/api/orders/mine/", params, headers=headers)

    def receipt(self, auth=None, **body):
        headers = {"Authorization": f"Bearer {auth}"} if auth else {}
        return self.client.post("/api/send-receipt/", body, content_type="application/json", headers=headers)

    def test_signed_in_shopper_sees_only_their_orders(self):
        response = self.mine(token())
        self.assertEqual([o["id"] for o in response.json()], [self.ada.id])

    def test_items_link_to_products_still_sold(self):
        Brand.objects.create(brand_id="b1", brand_name="Ada", slug="ada")
        for pid, status in (("PG_1", "active"), ("PG_2", "draft")):
            ProductMasterGroup.objects.create(product_id=pid, name=pid, slug=f"ada-tee-{pid[-1]}", status=status,
                                              brand_id="b1", type="tee", tier="basic", base_price=10)
        for pid in ("PG_1", "PG_2", "PG_GONE"):
            self.ada.items.create(product_id=pid, variant_id="V", size="M", color="red", quantity=1, price=10)
        items = self.mine(token()).json()[0]["items"]
        self.assertEqual({i["product_id"]: i["slug"] for i in items}, {"PG_1": "ada-tee-1", "PG_2": None, "PG_GONE": None})

    def test_claiming_to_be_someone_else_changes_nothing(self):
        response = self.mine(token(), clerkUserId="user_bob", email="user_bob@example.com")
        self.assertEqual([o["id"] for o in response.json()], [self.ada.id])

    def test_a_user_id_or_email_is_not_proof_of_identity(self):
        for params in ({"clerkUserId": "user_ada"}, {"email": "user_ada@example.com"}, {}):
            self.assertEqual(self.mine(**params).status_code, 401, params)

    def test_guest_gets_an_empty_history(self):
        response = self.mine(guestSessionId="g1")
        self.assertEqual((response.status_code, response.json()), (200, []))

    def test_payment_reference_opens_that_one_order(self):
        response = self.mine(paymentIntentId="pi_bob")
        self.assertEqual([o["id"] for o in response.json()], [self.bob.id])

    def test_bad_tokens_are_rejected(self):
        now = int(time.time())
        bad = {
            "forged signature": token(key=OTHER_KEY),
            "unsigned": jwt.encode({"sub": "user_ada"}, None, "none", headers={"kid": "k1"}),
            "expired": token(exp=now - 600, iat=now - 700),
            "no expiry": token(exp=None),
            "no user": token(user=None),
            "other Clerk app": token(iss="https://evil.clerk.accounts.dev"),
            "issued to another site": token(azp="https://evil.test"),
            "not a token": "garbage",
        }
        for name, value in bad.items():
            with self.subTest(name):
                self.assertEqual(self.mine(value).status_code, 401)

    @override_settings(CLERK_FRONTEND_API="")
    def test_unconfigured_clerk_rejects_everyone(self):
        self.assertEqual(self.mine(token()).status_code, 401)

    def test_unknown_key_ids_cannot_hammer_clerk(self):
        for i in range(5):
            self.mine(token(kid=f"unknown{i}"))
        self.assertLessEqual(self.jwks_get.call_count, 2)

    def test_receipt_can_only_be_resent_by_its_owner(self):
        self.assertEqual(self.receipt(token(), orderId=self.ada.id).status_code, 200)
        self.assertEqual(self.receipt(orderId=self.bob.id, paymentIntentId="pi_bob").status_code, 200)
        refused = [
            self.receipt(orderId=self.bob.id),
            self.receipt(token(), orderId=self.bob.id),
            self.receipt(orderId=self.bob.id, paymentIntentId="pi_ada"),
            self.receipt(token(), orderId=999999),
        ]
        self.assertEqual({r.status_code for r in refused}, {404})
        self.assertEqual(len({r.content for r in refused}), 1)  # does not reveal which orders exist

    def test_checkout_for_an_account_needs_that_accounts_token(self):
        def checkout(auth=None, **who):
            headers = {"Idempotency-Key": "k", **({"Authorization": f"Bearer {auth}"} if auth else {})}
            return self.client.post("/api/payments/create-checkout-session/", {"items": [], **who},
                                    content_type="application/json", headers=headers, secure=True)

        cart = Cart.objects.create(cart_id="ada", clerk_user_id="user_ada")
        self.assertEqual(checkout(clerkUserId="user_ada").status_code, 401)
        self.assertEqual(checkout(token("user_bob"), clerkUserId="user_ada").status_code, 401)
        self.assertEqual(checkout(token(key=OTHER_KEY), clerkUserId="user_ada").status_code, 401)
        # these two get past the identity check and stop at the empty cart
        for allowed in (checkout(token(), clerkUserId=cart.clerk_user_id), checkout(guestSessionId="g1")):
            self.assertIn("Cart is empty", allowed.json()["error"])

    def test_a_forged_token_cannot_sync_another_user(self):
        response = self.client.post("/api/sync-user/", headers={"Authorization": f"Bearer {token(key=OTHER_KEY)}"})
        self.assertEqual(response.status_code, 401)

    def test_retired_endpoints_are_gone(self):
        for path in ("/tools/orders.list", "/tools/orders.get?orderId=1", "/api/save-order/",
                     "/api/payments/create-payment-intent/", "/api/send-invoice-email/",
                     "/api/save-invoice-file/", "/api/download-invoice/?order_id=1"):
            self.assertEqual(self.client.get(path).status_code, 404, path)
