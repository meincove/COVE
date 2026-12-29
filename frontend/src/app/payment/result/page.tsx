import Link from "next/link";
import { redirect } from "next/navigation";
import ClearCart from "./ClearCart";

const DJANGO_BASE = process.env.DJANGO_BACKEND_URL || "http://127.0.0.1:8001";

const MESSAGES = {
  paid: ["Thank you for your order", "Your payment is confirmed. Your receipt will arrive by email."],
  confirming: ["We received your order", "Your bank is still confirming the payment. Your receipt will arrive by email once it goes through."],
  notPaid: ["Your payment was not completed", "You have not been charged, and your cart is still here."],
  unknown: ["We could not check your payment", "Please reload this page in a moment. If you paid, your receipt will arrive by email, so there is no need to pay again."],
} as const;

async function paymentState(sessionId: string): Promise<keyof typeof MESSAGES> {
  try {
    const res = await fetch(`${DJANGO_BASE}/api/payments/checkout-status/?session_id=${encodeURIComponent(sessionId)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return "unknown";
    const { status, paymentStatus } = await res.json();
    if (paymentStatus === "paid") return "paid";
    return status === "complete" ? "confirming" : "notPaid";
  } catch (e) {
    console.error("Could not read the payment status", e);
    return "unknown";
  }
}

export default async function PaymentResult({
  searchParams,
}: {
  searchParams: Promise<{ session_id?: string }>;
}) {
  const { session_id } = await searchParams;
  if (!session_id?.startsWith("cs_")) redirect("/checkoutpage");

  const state = await paymentState(session_id);
  const ordered = state === "paid" || state === "confirming";
  const [title, text] = MESSAGES[state];
  return (
    <main className="min-h-screen flex items-center justify-center bg-white text-black p-6">
      {ordered && <ClearCart sessionId={session_id} />}
      <div className="max-w-lg w-full text-center">
        <h1 className="text-2xl font-bold">{title}</h1>
        <p className="mt-2 text-gray-700">{text}</p>
        <div className="mt-6 flex items-center justify-center gap-3">
          <Link href="/shopping" className="px-4 py-2 rounded-full border border-gray-300">
            Keep shopping
          </Link>
          <Link href={state === "notPaid" ? "/checkoutpage" : "/orders"} className="px-4 py-2 rounded-full bg-black text-white">
            {state === "notPaid" ? "Back to checkout" : "View my orders"}
          </Link>
        </div>
      </div>
    </main>
  );
}
