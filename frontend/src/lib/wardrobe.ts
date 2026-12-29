import type { Order } from "@/types/orders";

export type Product = {
  slug: string;
  name: string;
  brand: string;
  type: string;
  price: number;
  sizes: Record<string, number>;
  colors: { colorName: string; hex: string; variantId: string; images: string[] }[];
};
export type ClosetItem = { product: Product; color?: Product["colors"][number]; size: string };

/** Django builds a product's slug from its ID: PG_TEE_COVE_1 -> pg-tee-cove-1 */
export const slugFromProductId = (id: string) => id.toLowerCase().replaceAll("_", "-");

/** What the shopper owns: each colour and size bought in a paid order, once. */
export function closetFrom(orders: Order[], products: Record<string, Product>): ClosetItem[] {
  const owned = new Map<string, ClosetItem>();
  for (const order of orders) {
    if (order.status !== "PAID") continue;
    for (const it of order.items) {
      const product = products[slugFromProductId(it.product_id)];
      if (!product) continue; // no longer sold
      const color = product.colors.find((c) => c.variantId === it.variant_id);
      owned.set(`${it.variant_id}-${it.size}`, { product, color, size: it.size });
    }
  }
  return [...owned.values()];
}

/** Values by how often they occur, most frequent first. */
export function ranked(values: (string | undefined)[]): { name: string; count: number; percentage: number }[] {
  const counts = new Map<string, number>();
  const known = values.filter((v): v is string => !!v);
  for (const v of known) counts.set(v, (counts.get(v) ?? 0) + 1);
  return [...counts]
    .map(([name, count]) => ({ name, count, percentage: Math.round((count / known.length) * 100) }))
    .sort((a, b) => b.count - a.count);
}
