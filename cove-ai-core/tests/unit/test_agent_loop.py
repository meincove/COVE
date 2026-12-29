"""The new agent's guards, with a scripted model and invented products. No network, no database."""
import asyncio
import json

import pytest

from app.agent import loop, stylist, tools
from app.schemas.agent import AgentIn


def row(id, type="hoodie", price=40.0, color="black", sizes=None):
    return {"id": id, "url": f"/product/{id}", "price": price, "sizes": {"M": 3} if sizes is None else sizes,
            "meta": {"name": f"{color} {type}", "slug": id.lower(), "type": type, "color": color, "gender": "unisex",
                     "fit": "regular", "material": "Cotton", "colors": [{"hex": "#000000"}]}}


SHOP = {r["id"]: r for r in [row("H1", price=39.13), row("H2", price=58.24), row("P1", "pants", 80.0), row("P2", "pants", 150.0)]}


@pytest.fixture
def agent(monkeypatch):
    """agent(message, [model turns], history) runs one turn. A model turn is a list of (tool, arguments)."""
    asked = []

    async def find(filters, vector=None, words="", sort="relevance", limit=6):
        rows = [r for r in SHOP.values() if r["meta"]["type"] in (filters.get("types") or [r["meta"]["type"]])
                and r["price"] <= (filters.get("max_price") or 1e9)]
        return (sorted(rows, key=lambda r: r["price"]) if sort == "price_low" else rows)[:limit]

    async def by_ids(ids):
        found = {k: r for r in SHOP.values() for k in (r["id"], r["meta"]["slug"])}
        return [found[i] for i in ids if i in found]

    async def embed(texts):
        return [None] * len(texts)

    for module in (tools, stylist):
        monkeypatch.setattr(module, "find", find)
        monkeypatch.setattr(module, "by_ids", by_ids)
        monkeypatch.setattr(module, "embed", embed)
    monkeypatch.setattr(tools, "policies", lambda: "- Returns: 30 days. Delivery 3-5 days.")
    monkeypatch.setattr(tools, "specs", lambda: [{"function": {"name": n}} for n in ("search_products", "reply")])

    def run(message, script, history=()):
        script = iter(script)

        async def call_tools(messages, specs, model, only=None):
            asked.append({"messages": list(messages), "only": only})
            step = next(script)
            if isinstance(step, Exception):
                raise step
            return {"role": "assistant", "tool_calls": [
                {"id": f"c{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
                for n, (name, args) in enumerate(step)]}, {}

        async def fetch_history(user, guest, limit):
            return list(history)

        monkeypatch.setattr(loop, "call_tools", call_tools)
        monkeypatch.setattr(stylist, "call_tools", call_tools)
        monkeypatch.setattr(loop.HistoryManager, "fetch_history", fetch_history)
        return asyncio.run(loop.run_turn(AgentIn(message=message, guestSessionId="g1")))

    run.asked = asked
    return run


SHOWN = [{"role": "user", "content": "black hoodies"},
         {"role": "assistant", "content": "Two hoodies.", "meta": {"items": [{"slug": "h2"}, {"slug": "h1"}]}}]


def test_a_follow_up_sees_what_is_on_screen_with_live_facts(agent):
    out = agent("the cheapest in M?", [[("reply", {"text": "The one for €39.13, and M is in stock.", "product_ids": ["H1"]})]], SHOWN)
    assert out.items[0].variantId == "H1" and out.items[0].price == 39.13
    context = agent.asked[0]["messages"][0]["content"]
    assert context.index('"id": "H2"') < context.index('"id": "H1"')  # "the second one" depends on the order


@pytest.mark.parametrize("bad", [
    {"text": "Only €19.99 today!", "product_ids": ["H1"]},
    {"text": "Shipping is €5.", "product_ids": []},
    {"text": "Look at this.", "product_ids": ["INVENTED"]},
    {"text": "In your bag?", "cart": {"product_id": "H1", "size": "XXL", "quantity": 1}},
    {"text": "In your bag?", "cart": {"product_id": "H1", "size": "M", "quantity": 99}},
    {"text": "Only 19.99 today!"},
    {"text": "Only $19.99 today!"},
    {"text": "It is €39.139."},
    {"text": ""},
    {"text": ["a list"]},
])
def test_an_untrue_reply_goes_back_to_the_model(agent, bad):
    good = {"text": "This one is €39.13.", "product_ids": ["H1"]}
    out = agent("hoodies", [[("reply", bad)], [("reply", good)]], SHOWN)
    assert out.answer == good["text"]
    assert "error" in agent.asked[1]["messages"][-1]["content"]


def test_a_model_that_keeps_inventing_never_reaches_the_shopper(agent):
    lie = [("reply", {"text": "It costs €1.", "product_ids": ["H1"]})]
    out = agent("hoodies", [[("search_products", {"types": ["hoodie"]})], lie, lie, lie])
    assert "€1" not in out.answer and {i.variantId for i in out.items} == {"H1", "H2"}
    assert agent.asked[-1]["only"] == "reply"


def test_the_cart_button_carries_the_checked_product(agent):
    out = agent("second one in M", [[("reply", {"text": "Shall I add it?", "cart": {"product_id": "H1", "size": "M", "quantity": 2}})]], SHOWN)
    assert out.kind == "cart_proposal"
    assert (out.cart_payload["variantId"], out.cart_payload["size"], out.cart_payload["quantity"]) == ("H1", "M", 2)


def test_when_the_model_is_down_the_shopper_still_gets_products(agent):
    out = agent("hoodies", [RuntimeError("down")])
    assert out.items and "can't chat" in out.answer


PIECES = {"request": "dinner", "budget": 150, "pieces": [{"types": ["hoodie"], "look_for": "x"}, {"types": ["pants"], "look_for": "y"}]}


def test_an_outfit_over_budget_goes_back_to_the_stylist(agent):
    out = agent("outfit under 150", [
        [("build_outfit", PIECES)],
        [("propose", {"outfits": [{"product_ids": ["H1", "P2"], "why": "over"}]})],
        [("propose", {"outfits": [{"product_ids": ["H1", "P1"], "why": "calm"}]})],
        [("reply", {"text": "Together €119.13."})]])
    assert [i.variantId for i in out.items] == ["H1", "P1"]
    assert {i.outfit_id for i in out.items} == {"outfit_1"}


def test_the_stylist_may_not_state_prices(agent):
    out = agent("outfit under 150", [
        [("build_outfit", PIECES)],
        [("propose", {"outfits": [{"product_ids": ["H1", "P1"], "why": "Only €5.00!"}]})] * 2,  # and answers twice at once
        [("propose", {"outfits": [{"product_ids": ["H1", "P1"], "why": "calm"}]})],
        [("reply", {"text": "One look."})]])
    assert {i.reason for i in out.items} == {"calm"}
    sent = agent.asked[2]["messages"]
    assert len(sent[-2]["tool_calls"]) == 1  # a call without an answer is an error for the provider


def test_a_product_to_keep_has_to_exist(agent):
    agent("outfit with this", [[("build_outfit", {**PIECES, "keep_ids": ["NOPE"]})], [("reply", {"text": "Which one?"})]])
    assert "keep_ids" in agent.asked[1]["messages"][-1]["content"]


def test_odd_optional_fields_do_no_harm(agent):
    out = agent("hoodies", [[("reply", {"text": "This.", "product_ids": ["H1"], "open_bag": "false", "suggestions": 5, "cart": {"product_id": ""}})]], SHOWN)
    assert out.kind == "recommendations"


def test_the_chat_sent_to_the_model_starts_with_the_shopper_and_has_no_repeats(agent):
    agent("ok", [[("reply", {"text": "Fine."})]], [SHOWN[1], SHOWN[0], SHOWN[1], SHOWN[1]])
    assert [m["role"] for m in agent.asked[0]["messages"]] == ["system", "user", "assistant", "user"]


def test_an_impossible_budget_never_reaches_the_stylist(agent):
    out = agent("outfit for 40", [[("build_outfit", {**PIECES, "budget": 40})], [("reply", {"text": "The cheapest pair is €119.13."})]])
    assert out.kind == "answer" and len(agent.asked) == 2


def test_size_chart():
    assert tools.recommend_size("hoodie", 180, 75)["size"] == "L"
    assert tools.recommend_size("dress", 180, 75)["size"] is None
    assert tools.recommend_size("hoodie", 210, 150)["note"]
    assert tools.recommend_size("hoodie", 0, 0)["size"] is None
