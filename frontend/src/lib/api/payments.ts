// cove-frontend/src/lib/api/payments.ts

export type CheckoutItem = {
  variantId: string;
  size: "S" | "M" | "L" | "XL";
  quantity: number;
};

export type CreateCheckoutSessionPayload = {
  items: CheckoutItem[];

  // NEW: shipping inputs for zone-based pricing
  country?: string; // ISO-2 ("DE", "FR", "US", "IN", ...)
  shippingSpeed?: "standard" | "express";
  totalWeightGrams?: number;

  // Existing identity/contact
  clerkUserId: string | null;
  guestSessionId: string | null;
  customer_email?: string | null;
  first_name?: string | null;
  last_name?: string | null;
};

export type CreateCheckoutSessionResponse = {
  id: string;   // Stripe Checkout Session id
  url: string;  // Stripe-hosted redirect URL
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE!;
if (!API_BASE) {
  // Helpful during dev if env is missing
  // eslint-disable-next-line no-console
  console.warn("NEXT_PUBLIC_API_BASE is not set");
}

/** Its message is written for the shopper */
export class CheckoutProblem extends Error {}

export async function createCheckoutSession(
  payload: CreateCheckoutSessionPayload,
  opts?: { signal?: AbortSignal; token?: string | null }
): Promise<CreateCheckoutSessionResponse> {
  const res = await fetch(`${API_BASE}/api/payments/create-checkout-session/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": crypto.randomUUID(),
      ...(opts?.token ? { Authorization: `Bearer ${opts.token}` } : {}),
    },
    body: JSON.stringify(payload), // ✅ forward everything (country, shippingSpeed, weight, etc.)
    signal: opts?.signal,
    credentials: "omit",
    cache: "no-store",
  });

  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    console.error("Checkout failed", res.status, detail);
    // The API words these for developers
    if (/Insufficient stock|Variant\/size not found/.test(detail)) throw new CheckoutProblem("An item in your cart is no longer available in that size or quantity. Please change it and try again.");
    if (res.status === 429) throw new CheckoutProblem("That was a lot of tries. Please wait a minute, then try again.");
    throw new Error(`HTTP ${res.status}`);
  }

  return (await res.json()) as CreateCheckoutSessionResponse;
}
