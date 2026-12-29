"""
Turns catalogue products into search-index rows (embedding text + metadata).

The catalogue file is flat: one record per colour variant.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from app.core.config_loader import get_outfit_config

log = logging.getLogger("cove.vector.backend_loader")

# Kept inside the service so it is present in the Docker image.
CATALOG_PATH = Path(__file__).resolve().parents[2] / "data" / "productVariantsFlat_final.json"

# Slots the outfit builder searches for that outfit_config.json files under "tops" or omits.
_OUTFIT_SLOTS = {
    "jacket": "outerwear", "coat": "outerwear", "blazer": "outerwear", "vest": "outerwear",
    "dress": "dress", "accessories": "accessories",
}


async def fetch_all_products() -> List[Dict[str, Any]]:
    """Load every product variant from the catalogue file."""
    text = await asyncio.to_thread(CATALOG_PATH.read_text, encoding="utf-8")
    products = json.loads(text)
    log.info("Loaded %d products from %s", len(products), CATALOG_PATH.name)
    return products


def transform_for_embedding(product: Dict[str, Any]) -> str:
    """
    Text used for both the embedding and keyword search.

    A missing field is left out. Writing a default such as "cotton" would state
    something false about the product in the one place search looks.
    """
    kind = " ".join(filter(None, [product.get("tier"), product.get("type")]))
    if product.get("gender"):
        kind += f" for {product['gender']}"
    lines = [product.get("name"), kind]
    for label, key in (("Brand", "brandId"), ("Material", "material"), ("Colour", "colorName")):
        if product.get(key):
            lines.append(f"{label}: {product[key]}")
    lines.append(product.get("description"))
    return "\n".join(line for line in lines if line)


def _outfit_category(product_type: str | None) -> str | None:
    kind = (product_type or "").lower().strip()
    return _OUTFIT_SLOTS.get(kind) or get_outfit_config()["category_mappings"].get(kind)


def get_product_metadata(product: Dict[str, Any]) -> Dict[str, Any]:
    """
    Metadata stored with each row. Search filters, the outfit builder and the answer
    verifier read it directly, some by snake_case and some by camelCase name, so both
    are written.
    """
    # Must equal the slug backend/catalog load_catalog creates, or product links 404.
    # The catalogue's own groupSlug is not unique and the backend does not store it.
    group_id = product.get("groupId")
    slug = group_id.lower().replace("_", "-") if group_id else None
    style = product.get("style") or {}
    images = product.get("images") or []
    variant_id = product.get("variantId")
    color = product.get("colorName")
    image = images[0] if images else None

    return {
        "product_id": group_id,
        "variant_id": variant_id,
        "variantId": variant_id,
        "slug": slug,
        "groupSlug": slug,
        "url": f"/product/{slug}" if slug else None,
        "name": product.get("name"),
        "brand": product.get("brandId"),
        "brand_id": product.get("brandId"),
        "tier": product.get("tier"),
        "type": product.get("type"),
        "outfit_category": _outfit_category(product.get("type")),
        "gender": product.get("gender"),
        "description": product.get("description"),
        "price": product.get("price"),
        "color": color,
        "colorName": color,
        "colors": [{"colorName": color, "hex": product.get("hex"), "variantId": variant_id}] if color else [],
        "material": product.get("material"),
        "fit": product.get("fit"),
        "sizes": product.get("sizes") or {},
        "image": image,
        "imageUrl": image,
        "images": images,
        "fabric": product.get("fabric"),
        "care": product.get("care"),
        "style": style,
        "style_tags": style.get("styleTags", []),
        "use_cases": style.get("useCases", []),
        "styleNotes": product.get("styleNotes"),
        "fitNotes": product.get("fitNotes"),
    }
