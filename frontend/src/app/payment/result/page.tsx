import Link from "next/link";
import { redirect } from "next/navigation";
import ClearCart from "./ClearCart";

export default async function PaymentResult({
  searchParams,
}: {
  searchParams: Promise<{ session_id?: string }>;
}) {
  const { session_id } = await searchParams;
  if (!session_id?.startsWith("cs_")) redirect("/checkoutpage");

  // shortcut: says "received", not "paid", because nothing here checks the session.
  // Upgrade when the backend has an endpoint for a session's payment status.
  return (
    <main className="min-h-screen flex items-center justify-center bg-white text-black p-6">
      <ClearCart sessionId={session_id} />
      <div className="max-w-lg w-full text-center">
        <h1 className="text-2xl font-bold">Thank you for your order</h1>
        <p className="mt-2 text-gray-700">
          We received it and are confirming your payment. Your receipt will arrive by email.
        </p>
        <div className="mt-6 flex items-center justify-center gap-3">
          <Link href="/shopping" className="px-4 py-2 rounded-full border border-gray-300">
            Keep shopping
          </Link>
          <Link href="/orders" className="px-4 py-2 rounded-full bg-black text-white">
            View my orders
          </Link>
        </div>
      </div>
    </main>
  );
}
