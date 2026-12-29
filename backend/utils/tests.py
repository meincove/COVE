"""An account named in a request must be proved. Uses really signed tokens from orders.tests."""
import json

from django.test import override_settings

from ai_profiles.models import AiConversationEvent
from catalog.models import Cart
from orders.tests import OTHER_KEY, SignedInTestCase, token

ROUTES = [
    ("get", "/ai_profiles/history/", "clerkUserId"),
    ("get", "/ai_profiles/session/facts/get/", "clerk_user_id"),
    ("post", "/ai_profiles/session/facts/", "clerk_user_id"),
    ("post", "/ai_profiles/history/log/", "clerk_user_id"),
    ("get", "/ai_profiles/profile.get", "clerkUserId"),
    ("post", "/ai_profiles/profile.update", "clerkUserId"),
    ("get", "/tools/cart.get", "clerkUserId"),
    ("post", "/tools/cart.add", "clerkUserId"),
    ("post", "/tools/cart.clear", "clerkUserId"),
]


@override_settings(SERVICE_KEY="between-our-servers")
class OwnerOnlyTests(SignedInTestCase):
    def call(self, method, path, body, auth=None, key=None, **extra):
        headers = {}
        if auth:
            headers["Authorization"] = f"Bearer {auth}"
        if key is not None:
            headers["X-Service-Key"] = key
        if method == "post":
            extra.setdefault("content_type", "application/json")
            body = body if isinstance(body, (str, bytes)) else json.dumps(body)
        return getattr(self.client, method)(path, body, headers=headers, **extra)

    def test_naming_an_account_needs_proof(self):
        for method, path, field in ROUTES:
            claim = {field: "user_ada"}
            with self.subTest(path):
                for proof in ({}, {"auth": token("user_bob")}, {"auth": token(key=OTHER_KEY)}, {"key": "wrong"}, {"key": ""}):
                    self.assertEqual(self.call(method, path, claim, **proof).status_code, 401, proof)
                for proof in ({"auth": token("user_ada")}, {"key": "between-our-servers"}):
                    self.assertNotEqual(self.call(method, path, claim, **proof).status_code, 401, proof)

    def test_guests_need_no_account(self):
        AiConversationEvent.objects.create(guest_session_id="g1", role="user", content="hi")
        response = self.call("get", "/ai_profiles/history/", {"guestSessionId": "g1"})
        self.assertEqual([i["content"] for i in response.json()["items"]], ["hi"])

    def test_the_claim_cannot_be_hidden(self):
        Cart.objects.create(cart_id="ada", clerk_user_id="user_ada")
        bob = token("user_bob")
        tricks = [
            self.call("get", "/tools/cart.get?clerkUserId=user_bob&clerkUserId=user_ada", {}, auth=bob),
            self.call("post", "/ai_profiles/session/facts/", {"clerkUserId": "user_bob", "clerk_user_id": "user_ada"}, auth=bob),
            self.call("post", "/tools/cart.clear", {"clerkUserId": ["user_ada"]}, auth=bob),
        ]
        self.assertEqual([r.status_code for r in tricks], [401] * 3)
        # a body this check cannot read must not reach a view that might read it differently
        utf7 = self.call("post", "/tools/cart.clear", '+AHsAIg-clerkUserId+ACI:+ACI-user_ada+ACIAfQ-',
                         content_type="application/json; charset=utf-7")
        self.assertEqual(utf7.status_code, 400)

    @override_settings(SERVICE_KEY="")
    def test_an_unset_service_key_opens_nothing(self):
        for key in ("", None):
            self.assertEqual(self.call("get", "/tools/cart.get", {"clerkUserId": "user_ada"}, key=key).status_code, 401)
