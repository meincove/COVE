"""What a stranger may do to the API."""
import json
import tempfile
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import URLPattern, get_resolver

from catalog.models import Brand, ProductImage, ProductMasterGroup, SizeStockPrice

# Every view a visitor may write to without signing in. Adding one is a decision, not an accident.
PUBLIC_WRITES = {
    "analytics.views.track_batch", "analytics.views.track_interaction",
    "orders.views.SendOrderReceiptView", "payments.views.create_checkout_session",
    "tools.cart_views.cart_add", "tools.cart_views.cart_clear", "tools.cart_views.cart_update",
    "tools.catalog_views.catalog_search", "tools.views.ping",
}


def api_views(patterns=None):
    for p in patterns if patterns is not None else get_resolver().url_patterns:
        if isinstance(p, URLPattern):
            view = getattr(p.callback, "cls", None)
            if view:
                yield f"{view.__module__}.{view.__name__}", view
        else:
            yield from api_views(p.url_patterns)


class PublicSurfaceTests(TestCase):
    def test_only_listed_views_accept_public_writes(self):
        writable = set()
        for name, view in api_views():
            for method in ("post", "put", "patch", "delete"):
                if hasattr(view, method):
                    request = type("Request", (), {"method": method.upper(), "user": None})()
                    if all(p().has_permission(request, view()) for p in view.permission_classes):
                        writable.add(name)
        self.assertEqual(writable - PUBLIC_WRITES, set())

    def test_a_stranger_cannot_change_a_price(self):
        response = self.client.put("/api/brands/b/products/p/", {}, content_type="application/json")
        self.assertIn(response.status_code, (401, 403))

    def test_public_brand_page_hides_business_details(self):
        brand = Brand.objects.create(brand_id="b1", brand_name="Acme", slug="acme", is_active=True)
        body = self.client.get(f"/api/brands/{brand.slug}/").json()
        self.assertEqual(body["brand_name"], "Acme")
        self.assertFalse([k for k in body if any(w in k for w in ("stripe", "vat", "tax", "iban", "phone", "contact"))])

    def test_only_active_products_are_public(self):
        for s in ("active", "draft", "trashed", "archived"):
            ProductMasterGroup.objects.create(product_id=s, name=s, slug=s, status=s, brand_id="b1", type="tee", tier="basic", base_price=10)
        listed = [p["slug"] for p in self.client.get("/api/products/").json()["results"]]
        self.assertEqual(listed, ["active"])
        self.assertEqual(self.client.get("/api/products/draft/").status_code, 404)

    def test_all_brands_fit_on_one_page_when_asked(self):
        Brand.objects.bulk_create(Brand(brand_id=f"b{i}", brand_name=f"b{i}", slug=f"b{i}") for i in range(15))
        self.assertEqual(len(self.client.get("/api/brands/?page_size=500").json()["results"]), 15)

    def test_debug_and_identity_routes_are_gone(self):
        for path in ("/api/debug/brands/", "/api/debug/products/", "/tools/identity.resolve", "/admin/"):
            self.assertEqual(self.client.get(path).status_code, 404, path)


class LoadCatalogTests(TestCase):
    def test_if_empty_loads_once_and_then_keeps_live_stock(self):
        products = [{"groupId": "G_1", "variantId": "V-1", "price": 10, "sizes": {"M": 5}, "brandId": "BoldHues",
                     "images": ["https://example.com/a.jpg"]}]
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            json.dump(products, f)
            f.flush()
            load = lambda: call_command("load_catalog", file=f.name, if_empty=True, stdout=StringIO())
            load()
            SizeStockPrice.objects.update(quantity=2)
            Brand.objects.all().delete()
            ProductImage.objects.update(image_name="https://example.com/gone.jpg")
            load()
        self.assertEqual(SizeStockPrice.objects.get().quantity, 2)
        self.assertEqual(ProductImage.objects.get().image_name, "https://example.com/a.jpg")
        self.assertEqual(Brand.objects.get().slug, "boldhues")
