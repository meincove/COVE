import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { closetFrom, slugFromProductId, type Product } from "@/lib/wardrobe";
import { useWardrobeStore } from "@/store/wardrobeStore";
import type { Order } from "@/types/orders";
import { getJson } from "@/utils/api";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8001";

/** Everything the dashboard shows: orders, wishlist and outfits, joined with live product data. */
export function useWardrobe() {
  const { getToken, isSignedIn } = useAuth();
  const { wishlist, outfits } = useWardrobeStore();
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState(false);
  // null: looked up, not sold any more
  const [products, setProducts] = useState<Record<string, Product | null>>({});

  const load = useCallback(async () => {
    setError(false);
    try {
      const token = await getToken();
      setOrders(await getJson<Order[]>(`${API_BASE}/api/orders/mine/`, { headers: { Authorization: `Bearer ${token}` } }));
    } catch (e) {
      console.error("Failed to load orders", e);
      setError(true);
    }
  }, [getToken]);

  useEffect(() => {
    if (isSignedIn) load();
  }, [isSignedIn, load]);

  const missing = useMemo(() => {
    const bought = (orders ?? []).flatMap((o) => o.items.map((i) => slugFromProductId(i.product_id)));
    return [...new Set([...bought, ...wishlist, ...outfits.flatMap((o) => o.slugs)])].filter((s) => !(s in products));
  }, [orders, wishlist, outfits, products]);

  useEffect(() => {
    if (!missing.length) return;
    let cancelled = false;
    Promise.all(
      missing.map(async (slug) => {
        const res = await fetch(`/api/catalog/product?slug=${encodeURIComponent(slug)}`).catch(() => null);
        return [slug, res?.ok ? ((await res.json()).product as Product) : null] as const;
      }),
    ).then((found) => {
      if (!cancelled) setProducts((p) => ({ ...p, ...Object.fromEntries(found) }));
    });
    return () => {
      cancelled = true;
    };
  }, [missing]);

  const known = useMemo(
    () => Object.fromEntries(Object.entries(products).filter(([, p]) => p)) as Record<string, Product>,
    [products],
  );
  return {
    loading: (!orders && !error) || missing.length > 0,
    error,
    reload: load,
    orders: orders ?? [],
    products: known,
    closet: useMemo(() => closetFrom(orders ?? [], known), [orders, known]),
    wishlist: wishlist.flatMap((s) => known[s] ?? []),
    outfits,
  };
}

export type Wardrobe = ReturnType<typeof useWardrobe>;
