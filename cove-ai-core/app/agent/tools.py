"""
What the shopping agent can look up. Prices, sizes and stock come from the shop's own tables
at the moment of asking; the model only chooses filters.
"""
import json
import logging
import re
from functools import lru_cache
from pathlib import Path

from fastapi.concurrency import run_in_threadpool
from psycopg.rows import dict_row

from app.providers.embedding import embed_texts
from app.schemas.agent import AgentItem
from app.vector.store import get_conn_sync

log = logging.getLogger("cove.agent")

# The search index says what a product is; the checkout's table says what it costs and which sizes are left.
# shortcut: one price per product, as in all of today's catalogue. Return a price per size once a brand prices sizes apart.
PRODUCTS = """
    SELECT * FROM (
        SELECT d.id, d.url, d.meta, d.embedding, d.title || ' ' || d.text AS words, live.price, live.sizes
        FROM ai_core.docs d
        JOIN (SELECT variant_id, min(price)::float AS price,
                     jsonb_object_agg(size, quantity) FILTER (WHERE quantity > 0) AS sizes
              FROM catalog_sizestockprice GROUP BY variant_id) live ON live.variant_id = d.id
        WHERE d.kind = 'product'
    ) p WHERE true
"""
FILTERS = {
    "types": "meta->>'type' = ANY(%s)",
    "colors": "meta->>'color' = ANY(%s)",
    "not_colors": "meta->>'color' <> ALL(%s)",
    "gender": "meta->>'gender' IN (%s, 'unisex')",
    "min_price": "price >= %s",
    "max_price": "price <= %s",
    "size": "jsonb_exists(sizes, %s)",
    "fits": "meta->>'fit' = ANY(%s)",
    "patterns": "meta#>>'{style,pattern}' = ANY(%s)",
    "brand": "lower(meta->>'brand') = lower(%s)",
    "material": "meta->>'material' ILIKE '%%' || %s || '%%'",
}
LISTS = {"types", "colors", "not_colors", "fits", "patterns"}
SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL"]
ORDER = {"price_low": "price, id", "price_high": "price DESC, id"}


def _rows(sql, params=()):
    with get_conn_sync() as conn, conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, params).fetchall()


def _where(filters):
    # Models send "" and [] for "no preference".
    used = {k: v for k, v in filters.items() if k in FILTERS and v not in (None, "", [], 0)}
    used = {k: [v] if k in LISTS and isinstance(v, str) else v for k, v in used.items()}
    return "".join(f" AND {FILTERS[k]}" for k in used) + " AND sizes IS NOT NULL", list(used.values())


async def embed(texts):
    """Vectors for the texts, or None for each if the embedding model is down: search then goes by words."""
    try:
        return await embed_texts(texts)
    except Exception as e:
        log.warning("embedding failed, searching by words: %s", e)
        return [None] * len(texts)


async def find(filters, vector=None, words="", sort="relevance", limit=6):
    where, params = _where(filters)
    if sort in ORDER:
        order = ORDER[sort]
    elif vector is not None:
        order, params = "embedding <=> %s::vector", [*params, vector]
    else:
        order = "ts_rank(to_tsvector('english', words), replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery) DESC, id"
        params = [*params, words]
    return await run_in_threadpool(_rows, f"{PRODUCTS}{where} ORDER BY {order} LIMIT %s", [*params, limit])


async def by_ids(ids):
    """Live rows for variant IDs or product slugs, in the order given."""
    rows = await run_in_threadpool(_rows, PRODUCTS + " AND (id = ANY(%s) OR meta->>'slug' = ANY(%s))", [ids, ids]) if ids else []
    found = {key: r for r in rows for key in (r["id"], r["meta"]["slug"])}
    return [found[i] for i in ids if i in found]


def card(row):
    """The facts a model sees about one product."""
    m, style, fabric = row["meta"], row["meta"].get("style") or {}, row["meta"].get("fabric") or {}
    hexes = [c["hex"] for c in m.get("colors") or [] if c.get("hex")]
    return {
        "id": row["id"], "name": m["name"], "type": m["type"], "color": m["color"], "hex": hexes[0] if hexes else None,
        "price": row["price"], "gender": m["gender"], "fit": m["fit"], "material": m["material"],
        "pattern": style.get("pattern"), "dress_code": style.get("dressCode"), "logo": style.get("logoPlacement"),
        "warmth": fabric.get("warmth"), "sizes_in_stock": sorted(row["sizes"] or {}, key=SIZE_ORDER.index),
    }


def item(row, **extra) -> AgentItem:
    """The same product in the shape the shop's chat shows."""
    m = row["meta"]
    return AgentItem(
        title=m["name"], url=row["url"], slug=m["slug"], variantId=row["id"], type=m["type"], tier=m.get("tier"),
        color=m["color"], gender=m["gender"], brand=m.get("brand"), material=m["material"], fit=m["fit"],
        price=row["price"], imageUrl=m.get("imageUrl"), **extra)


@lru_cache(maxsize=1)
def vocabulary():
    """Every value the catalogue uses for colour, type and so on. Read once: the index changes only on deploy."""
    return {name: [r["v"] for r in _rows(f"SELECT DISTINCT {field} AS v FROM ai_core.docs WHERE kind = 'product' ORDER BY 1") if r["v"]]
            for name, field in {"types": "meta->>'type'", "colors": "meta->>'color'", "fits": "meta->>'fit'",
                                "patterns": "meta#>>'{style,pattern}'", "brand": "meta->>'brand'"}.items()}


@lru_cache(maxsize=1)
def policies():
    # shortcut: all policies fit in the prompt (about 100 words). Make them a search once they pass a page.
    return "\n".join(f"- {r['title']}: {r['text']}" for r in _rows(
        "SELECT title, text FROM ai_core.docs WHERE kind IN ('policy', 'size_policy') ORDER BY title"))


async def search_products(query="", sort="relevance", limit=6, **filters):
    """Returns (rows, what the model is told)."""
    vector = (await embed([query]))[0] if query and sort not in ORDER else None
    rows = await find(filters, vector, query, sort, max(1, min(int(limit or 6), 12)))
    if rows:
        return rows, {"products": [card(r) for r in rows]}

    # Nothing fits, so say which wish is in the way. The agent can then offer something true.
    without = {}
    for name in filters:
        where, params = _where({k: v for k, v in filters.items() if k != name})
        got = (await run_in_threadpool(_rows, f"SELECT count(*) AS n, min(price) AS low, max(price) AS high FROM ({PRODUCTS}{where}) x", params))[0]
        if got["n"]:
            without[name] = {"products": got["n"], "cheapest": got["low"], "dearest": got["high"]}
    return [], {"products": [], "would_match_without": without}


CHART_FOR = {"sweater": "sweatshirt", "shorts": "pants", "skirt": "pants"}


@lru_cache(maxsize=1)
def _charts():
    return json.loads((Path(__file__).parents[2] / "data/fitRules.json").read_text())


def recommend_size(product_type, height_cm, weight_kg, gender="unisex", fit="regular"):
    """The shop's height and weight chart. Where sizes overlap, the one whose middle is nearest wins."""
    kind = CHART_FOR.get(product_type, product_type)
    who = {"male": "men", "female": "women"}.get(gender, "unisex")
    charts = [c for c in _charts() if c["type"] == kind and c["gender"] in (who, "unisex")]
    if not charts or not height_cm or not weight_kg:
        return {"size": None, "note": "No size chart, or height or weight is missing. Ask for what is missing (height, weight, gender), or suggest their usual size."}
    chart = next((c for c in charts if c["fit"] == fit), charts[0])

    def distance(r):
        middle = lambda low, high: ((low + high) / 2, (high - low) / 2)
        (h, dh), (w, dw) = middle(r["height_min"], r["height_max"]), middle(r["weight_min"], r["weight_max"])
        return max(abs(height_cm - h) / dh, abs(weight_kg - w) / dw)

    ranked = sorted(chart["ranges"], key=distance)
    fits = sorted((r["size"] for r in chart["ranges"] if distance(r) <= 1), key=SIZE_ORDER.index)
    return {"size": ranked[0]["size"], "sizes_that_fit": fits, "chart": f"{kind}, {chart['gender']}, {chart['fit']} fit",
            "note": None if fits else "These measurements are outside the chart, so this is only the nearest size."}


MONEY = re.compile(r"(?:€|EUR|\$)\s?(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)(?:,-)?\s?(?:€|EUR\b|euros?\b)|\b(\d+[.,]\d{2})\b", re.I)


def amounts(text):
    """Everything in a text that reads like a price."""
    return {round(float(next(filter(None, found)).replace(",", ".")), 3) for found in MONEY.findall(text)}


def numbers(text):
    return {round(float(n.replace(",", ".")), 2) for n in re.findall(r"\d+(?:[.,]\d{1,2})?", text)}


def _filter_schema():
    v = vocabulary()
    pick = lambda name, about: {"type": "array", "items": {"type": "string", "enum": v[name]}, "description": about}
    return {
        "types": pick("types", "Product types to include."),
        "colors": pick("colors", "Only these shades. Include every shade that fits the wish: 'blue' covers navy, royal blue and so on."),
        "not_colors": pick("colors", "Shades the shopper does not want."),
        "gender": {"type": "string", "enum": ["male", "female"], "description": "Who will wear it, only if known. Unisex is always included."},
        "min_price": {"type": "number"}, "max_price": {"type": "number", "description": "Highest price per product, in euros."},
        "size": {"type": "string", "enum": SIZE_ORDER, "description": "Only products with this size in stock."},
        "fits": pick("fits", "Only if they asked for a cut."), "patterns": pick("patterns", "Only if they asked for a pattern."),
        "brand": {"type": "string", "enum": v["brand"]},
        "material": {"type": "string", "description": "One word such as wool or linen, only if they asked for it."},
    }


def _tool(name, description, properties, required=()):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(required)}}}


@lru_cache(maxsize=1)
def specs():
    filters = _filter_schema()
    return [
        _tool("search_products", "Search the shop. Only products in stock come back, with live prices and sizes.", {
            "query": {"type": "string", "description": "Style, occasion or anything the filters cannot say, in English."},
            **filters, "sort": {"type": "string", "enum": ["relevance", *ORDER], "description": "Use price_low or price_high for cheapest or most expensive."},
            "limit": {"type": "integer", "description": "How many to return, 6 by default."}}),
        _tool("build_outfit", "Ask the stylist for complete outfits that go together. Use it for any outfit, look, or 'what goes with this'.", {
            "request": {"type": "string", "description": "Everything the stylist should know in the shopper's terms: occasion, taste, season, colours they like or avoid, clothes they already own."},
            "pieces": {"type": "array", "description": "The pieces to find. Leave out clothes they already own. Usually a top and a bottom, or a dress, plus a jacket if wanted.", "items": {
                "type": "object", "properties": {"types": filters["types"], "look_for": {"type": "string", "description": "What suits the request, in English."},
                                                 "colors": filters["colors"]}, "required": ["types", "look_for"]}},
            "budget": {"type": "number", "description": "Most the whole outfit may cost, in euros. Leave out if they gave none."},
            "gender": filters["gender"], "size": filters["size"],
            "keep_ids": {"type": "array", "items": {"type": "string"}, "description": "IDs of shown products that must stay in the outfit."}},
            ["request", "pieces"]),
        _tool("recommend_size", "Look up the size chart. Needs height and weight.", {
            "product_type": filters["types"]["items"], "height_cm": {"type": "number"}, "weight_kg": {"type": "number"},
            "gender": {"type": "string", "enum": ["male", "female", "unisex"]}, "fit": {"type": "string", "enum": vocabulary()["fits"]}},
            ["product_type", "height_cm", "weight_kg"]),
        _tool("get_orders", "The signed-in shopper's own recent orders.", {}),
        _tool("reply", "Answer the shopper. This ends your turn.", {
            "text": {"type": "string", "description": "What the shopper reads: short, plain sentences in their language, no lists of products."},
            "product_ids": {"type": "array", "items": {"type": "string"}, "description": "Products to show as cards, best first. Empty if none are needed."},
            "cart": {"type": "object", "description": "Only if they asked to add or buy one: offers a button that puts it in the bag.", "properties": {
                "product_id": {"type": "string"}, "size": {"type": "string", "enum": SIZE_ORDER}, "quantity": {"type": "integer"}},
                "required": ["product_id", "size", "quantity"]},
            "open_bag": {"type": "boolean", "description": "True if they want to see their bag, check out or pay: shows a button to the bag."},
            "suggestions": {"type": "array", "items": {"type": "string"}, "description": "Up to 3 short things the shopper might say next."}},
            ["text"]),
    ]
