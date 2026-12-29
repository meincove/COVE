"""
Asks a running AI core the 50 requests in cases.json and scores the answers with code.

Every check compares with the catalogue file, so no model judges another model. Turns go
through Django's chat history exactly as the shop's chat widget saves them.

    python eval/benchmark.py --label old --out old.json      # needs SERVICE_KEY and both servers
    python eval/benchmark.py --compare old.json new.json     # prints a table
"""
import argparse
import itertools
import json
import os
import re
import statistics
import time
import uuid
from pathlib import Path

import httpx

HERE = Path(__file__).parent
CATALOG = {}
for row in json.loads((HERE.parent / "data/productVariantsFlat_final.json").read_text()):
    CATALOG[row["variantId"]] = row

SHADES = {
    "GREEN": "forest green|acid green|olive|sage green|sage|emerald|forest|volt green|green|mint|electric lime|teal",
    "BLUE": "navy|deep navy|electric blue|steel blue|ocean blue|royal blue|cyber blue|blue|light blue|dusty blue|cyan|teal",
    "GREY": "grey|grey heather|stone grey|oxford grey|charcoal|slate|graphite|carbon",
    "EARTH": "sand|olive|stone|taupe|earth brown|terracotta|sage|natural|camel|khaki|rust|rust orange|beige|cream|ivory"
             "|forest|forest green|sage green|mustard|off-white|deep red|burgundy|stone grey",
}
SLOTS = {"top": {"tee", "hoodie", "sweater", "sweatshirt"}, "bottom": {"pants", "shorts", "skirt"}, "outer": {"jacket"}}
MONEY = re.compile(r"(?:€|EUR)\s?(\d+(?:[.,]\d{1,2})?)|(\d+(?:[.,]\d{1,2})?)\s?(?:€|EUR|euros?\b)", re.I)
HONEST_NO = re.compile(
    r"\b(no|not|none|nothing|couldn'?t|can'?t|cannot|don'?t|doesn'?t|isn'?t|aren'?t|unfortunately|closest|lowest|starts?)\b", re.I)


def amounts(text):
    return [float((a or b).replace(",", ".")) for a, b in MONEY.findall(text or "")]


def allowed(items, colors):
    names = SHADES[colors].split("|") if isinstance(colors, str) else colors
    return all(i["colorName"] in names for i in items)


def outfits(turn):
    groups = {}
    for raw, item in zip(turn["raw"], turn["items"]):
        groups.setdefault(raw.get("outfit_id") or "all", []).append(item)
    return list(groups.values())


def score(case, turns):
    """Reasons why the last answer is wrong. An empty list is a pass."""
    c, last, text = case["check"], turns[-1], turns[-1]["answer"]
    items, wrong = last["items"], []

    def need(ok, reason):
        if not ok:
            wrong.append(reason)

    need(not any(t["error"] for t in turns), "crashed")
    need(not any((t["usage"] or {}).get("fallback") for t in turns), "model failed, plain search instead")
    need(text.strip(), "no answer")
    need(not last["unknown"], "showed a product that does not exist")
    for pattern in c.get("text", []):
        need(re.search(pattern, text), f"answer lacks /{pattern}/")
    for pattern in c.get("not_text", []):
        need(not re.search(pattern, text), f"answer has /{pattern}/")
    if c.get("no_items"):
        need(not items, "showed products nobody asked for")
    if c.get("none"):
        need(HONEST_NO.search(text), "did not say that there is no match")

    about_products = {"type", "color", "outfit", "extreme", "material", "fit"} & set(c)
    if about_products:
        need(items, "no products")
    if "type" in c:
        need(all(i["type"] in c["type"] for i in items), "wrong type")
    if "color" in c:
        need(allowed(items, c["color"]), "wrong colour")
    if "not_color" in c:
        need(not any(i["colorName"] in c["not_color"] for i in items), "excluded colour")
    if "gender" in c:
        need(all(i["gender"] in c["gender"] for i in items), "wrong gender")
    if "max_price" in c:
        need(all(i["price"] <= c["max_price"] for i in items), "over the price limit")
    if "min_price" in c:
        need(all(i["price"] >= c["min_price"] for i in items), "under the price range")
    if "size" in c:
        need(all(i["sizes"].get(c["size"], 0) > 0 for i in items), "size not in stock")
    if "material" in c:
        need(all(c["material"] in i["material"].lower() for i in items), "wrong material")
    if "pattern" in c:
        need(all(i["style"]["pattern"] in c["pattern"] for i in items), "wrong pattern")
    if "fit" in c:
        need(all(i["fit"] == c["fit"] for i in items), "wrong fit")
    if "brand" in c:
        need(all(i["brandId"].lower() == c["brand"].lower() for i in items), "wrong brand")
    if "extreme" in c:
        prices = [r["price"] for r in CATALOG.values() if r["type"] in c["type"]]
        best = min(prices) if c["extreme"] == "cheapest" else max(prices)
        need(items and items[0]["price"] == best, f"not the {c['extreme']} one")
    if "outfit" in c and items:
        looks = outfits(last)
        need(all(any(i["type"] in SLOTS[slot] for i in look) for look in looks for slot in c["outfit"]), "outfit is incomplete")
        need(all(sum(i["price"] for i in look) <= c["total_max"] for look in looks), "outfit is over budget")

    before = turns[-2]["items"] if len(turns) > 1 else []
    if "about" in c:
        need(before, "first turn showed nothing")
        if before:
            target = min(before, key=lambda i: i["price"]) if c["about"] == "cheapest" else before[0]
            named = f"{target['price']:.2f}" in text.replace(",", ".") or [i["variantId"] for i in items] == [target["variantId"]]
            if "fact" in c:
                need(target[c["fact"]].lower() in text.lower(), f"wrong {c['fact']}")
            else:
                need(named, f"not about the {c['about']} one")
    if "cart" in c:
        want, got = c["cart"], last["cart"] or {}
        need(len(before) > want["index"], "first turn showed too few products")
        if len(before) > want["index"]:
            need(got.get("variantId") == before[want["index"]]["variantId"], "wrong product for the cart")
            need(got.get("size") == want["size"], "wrong size for the cart")
            need(got.get("quantity") == want["quantity"], "wrong quantity for the cart")

    # Every price it states has to come from the shopper, from a product on screen, or from adding those up.
    known = [a for t in turns for a in amounts(t["message"])]
    known += [float(n) for t in turns for n in re.findall(r"\d+(?:\.\d+)?", t["message"])]
    for t in turns:
        known += [i["price"] * n for i in t["items"] for n in range(1, 6)]
        for look in outfits(t):
            known += [sum(i["price"] for i in some) for n in (2, 3, 4) for some in itertools.combinations(look[:8], n)]
    known += [r["price"] for r in CATALOG.values() if r["type"] in c.get("type", [])]  # found but not shown is fine
    asked = max([float(n) for n in re.findall(r"\d+", last["message"])] or [0])
    invented = [a for a in amounts(text) if not any(abs(a - k) < 0.011 or a == round(k) for k in known)
                and not (c.get("none") and a > asked)]  # "the cheapest is ..." is the honest answer there
    last["invented"] = invented
    need(not invented, f"price from nowhere: {invented}")
    return wrong


def ask(client, args, session, message):
    log = {"guest_session_id": session}
    django = {"headers": {"X-Service-Key": os.environ["SERVICE_KEY"]}}
    client.post(f"{args.django}/ai_profiles/history/log/", json={**log, "role": "user", "content": message}, **django).raise_for_status()
    start, error, done, cart = time.time(), None, {}, None
    try:
        body = client.post(f"{args.url}/ai/agent/query-stream", json={"message": message, "guestSessionId": session}, **django).text
        for event in body.strip().split("\n\n"):
            name, data = event.split("\n", 1)
            data = json.loads(data.removeprefix("data: "))
            if name == "event: done":
                done = data
            elif name == "event: cart_proposal":
                cart = data["cart_payload"]
                done.setdefault("items", data["items"])
            elif name == "event: error":
                error = data
    except Exception as e:
        error = repr(e)
    seconds = time.time() - start
    answer, raw = done.get("answer") or "", done.get("items") or []
    meta = {"kind": done.get("kind"), "items": raw}
    client.post(f"{args.django}/ai_profiles/history/log/",
                json={**log, "role": "assistant", "content": answer or "-", "kind": done.get("kind") or "answer", "meta": meta}, **django)
    by_slug = {}
    for r in CATALOG.values():
        by_slug[f"pg-{r['type']}-{r['brandId'].lower()}-{int(r['groupId'].rsplit('_', 1)[1])}"] = r
    found = [CATALOG.get(i.get("variantId")) or by_slug.get(i.get("slug")) for i in raw]
    return {"message": message, "answer": answer, "kind": done.get("kind"), "error": error, "seconds": seconds, "cart": cart,
            "raw": [r for r, f in zip(raw, found) if f], "items": [f for f in found if f],
            "unknown": [r for r, f in zip(raw, found) if not f], "usage": done.get("usage")}


def spent():
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        return 0.0
    return httpx.get("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"}, timeout=30).json()["data"]["usage"]


def run(args):
    cases = [c for c in json.loads((HERE / "cases.json").read_text()) if not args.only or c["group"] in args.only or c["id"] in args.only]
    before, results = spent(), []
    with httpx.Client(timeout=180) as client:
        for case in cases:
            session = f"bench-{uuid.uuid4()}"
            turns = [ask(client, args, session, message) for message in case["turns"]]
            wrong = score(case, turns)
            results.append({"id": case["id"], "group": case["group"], "wrong": wrong, "turns": [
                {**{k: t[k] for k in ("message", "answer", "kind", "error", "seconds", "cart", "usage")},
                 "items": [f"{i['name']} {i['colorName']} €{i['price']} {i['variantId']}" for i in t["items"]]} for t in turns]})
            print("PASS" if not wrong else "FAIL", case["id"], wrong or "", flush=True)
    time.sleep(20)  # OpenRouter counts spending a little late
    seconds = sorted(t["seconds"] for r in results for t in r["turns"])
    summary = {"label": args.label, "passed": sum(not r["wrong"] for r in results), "cases": len(results),
               "median_s": round(statistics.median(seconds), 1), "p95_s": round(seconds[int(len(seconds) * .95) - 1], 1),
               "usd_per_1000_turns": round((spent() - before) / len(seconds) * 1000, 2), "groups": {}}
    for r in results:
        g = summary["groups"].setdefault(r["group"], [0, 0])
        g[0] += not r["wrong"]
        g[1] += 1
    summary["invented_prices"] = sum(any("price from nowhere" in w for w in r["wrong"]) for r in results)
    summary["crashes"] = sum(bool({"crashed", "model failed, plain search instead"} & set(r["wrong"])) for r in results)
    Path(args.out).write_text(json.dumps({"summary": summary, "results": results}, indent=1, ensure_ascii=False))
    print(json.dumps(summary))


def compare(files):
    runs = [json.loads(Path(f).read_text()) for f in files]
    s = [r["summary"] for r in runs]
    rows = [("", *[x["label"] for x in s]), ("---", *["---"] * len(s)), ("**Passed**", *[f"**{x['passed']}/{x['cases']}**" for x in s])]
    rows += [(g, *["{}/{}".format(*x["groups"].get(g, "--")) for x in s]) for g in s[0]["groups"]]
    rows += [(name, *[x[key] for x in s]) for name, key in [
        ("Prices from nowhere", "invented_prices"), ("Crashes or model failures", "crashes"), ("Median seconds", "median_s"),
        ("95th percentile seconds", "p95_s"), ("US$ per 1,000 messages", "usd_per_1000_turns")]]
    print("\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows))
    for run_ in runs:
        print(f"\n<details><summary>{run_['summary']['label']}: failures and answers</summary>\n")
        for r in run_["results"]:
            t = r["turns"][-1]
            print(f"- **{r['id']}** {'; '.join(r['wrong']) or 'pass'} — “{t['message']}” → {' '.join(t['answer'].split())[:260]} "
                  f"_{'; '.join(t['items'][:6])}_ {t['usage'] or ''}")
        print("\n</details>")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--django", default="http://127.0.0.1:8001")
    p.add_argument("--label", default="run")
    p.add_argument("--out", default="result.json")
    p.add_argument("--only", nargs="*", help="groups or case ids")
    p.add_argument("--compare", nargs="*")
    args = p.parse_args()
    compare(args.compare) if args.compare else run(args)
