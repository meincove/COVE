// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Order } from "@/types/orders";
// @ts-expect-error Node needs the file extension; the app's TypeScript settings do not allow it
import { closetFrom, ranked } from "./wardrobe.ts";

const tee = { slug: "pg-tee-cove-1", name: "Tee", brand: "COVE", type: "tee", price: 10, sizes: {}, colors: [{ colorName: "white", hex: "#fff", variantId: "V1", images: [] }] };
const order = (status: string, slug: string | null, size = "M") => ({ status, items: [{ slug, variant_id: "V1", size }] }) as unknown as Order;

test("the closet holds each paid item once", () => {
  const orders = [order("PAID", tee.slug), order("PAID", tee.slug), order("PAID", tee.slug, "L"), order("REFUNDED", tee.slug, "S"), order("PENDING", tee.slug, "XS"), order("PAID", null)];
  const closet = closetFrom(orders, { [tee.slug]: tee });
  assert.deepEqual(closet.map((c) => c.size), ["M", "L"]);
  assert.equal(closet[0].color?.colorName, "white");
});

test("ranked orders by frequency and ignores missing values", () => {
  assert.deepEqual(ranked(["tee", "hoodie", "tee", undefined, "tee"]), [
    { name: "tee", count: 3, percentage: 75 },
    { name: "hoodie", count: 1, percentage: 25 },
  ]);
  assert.deepEqual(ranked([]), []);
});
