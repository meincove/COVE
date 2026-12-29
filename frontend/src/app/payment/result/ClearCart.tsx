"use client";

import { useEffect } from "react";
import { useCartStore } from "@/store/cartStore";

// Reopening an old confirmation link must not empty a newer cart
export default function ClearCart({ sessionId }: { sessionId: string }) {
  const clearCart = useCartStore((s) => s.clearCart);
  useEffect(() => {
    if (sessionStorage.getItem("checkout_session") !== sessionId) return;
    sessionStorage.removeItem("checkout_session");
    clearCart();
  }, [clearCart, sessionId]);
  return null;
}
