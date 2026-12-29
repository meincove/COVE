"""The search index must describe the real product. No network or database needed."""
import json
import re
from pathlib import Path

import pytest

from app.vector.backend_loader import (
    CATALOG_PATH,
    get_product_metadata,
    transform_for_embedding,
)

CATALOG = json.loads(Path(CATALOG_PATH).read_text(encoding="utf-8"))


def field(text, label):
    return re.search(rf"^{label}: (.*)$", text, re.M).group(1)


def test_text_carries_the_products_own_brand_material_and_colour():
    for product in CATALOG:
        text = transform_for_embedding(product)
        assert field(text, "Brand") == product["brandId"]
        assert field(text, "Material") == product["material"]
        assert field(text, "Colour") == product["colorName"]


def test_text_omits_unknown_facts_instead_of_inventing_them():
    text = transform_for_embedding({"name": "Mystery top", "type": "tee"})
    assert "cotton" not in text.lower()
    assert "unknown" not in text.lower()
    assert "None" not in text


def test_metadata_has_every_field_search_filters_and_the_verifier_read():
    for product in CATALOG:
        meta = get_product_metadata(product)
        assert meta["brand"] == product["brandId"]
        assert meta["variantId"] == meta["variant_id"] == product["variantId"]
        assert meta["colorName"] == meta["color"] == product["colorName"]
        assert meta["colors"][0]["colorName"] == product["colorName"]
        assert meta["sizes"] == product["sizes"]
        assert meta["price"] == product["price"]
        assert meta["outfit_category"]


def test_product_links_use_the_slug_the_backend_serves():
    """Same rule as backend load_catalog; groupSlug is not unique and 404s there."""
    slugs = set()
    for product in CATALOG:
        meta = get_product_metadata(product)
        expected = product["groupId"].lower().replace("_", "-")
        assert meta["slug"] == meta["groupSlug"] == expected
        assert meta["url"] == f"/product/{expected}"
        slugs.add(expected)
    assert len(slugs) == len(CATALOG)


@pytest.mark.parametrize("kind,category", [
    ("hoodie", "tops"), ("jacket", "outerwear"), ("skirt", "bottoms"),
    ("dress", "dress"), ("accessories", "accessories"),
])
def test_outfit_category(kind, category):
    assert get_product_metadata({"type": kind})["outfit_category"] == category
