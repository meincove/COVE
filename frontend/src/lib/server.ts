// Server only: how our API routes identify the shopper to the backends.
import { auth } from "@clerk/nextjs/server";
import type { NextRequest } from "next/server";

/** The signed-in shopper's token, which Django verifies. Guests send none. */
export async function shopperAuth(): Promise<Record<string, string>> {
  const token = await (await auth()).getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * POST to the AI core, which accepts only this server and trusts the user ID it sends.
 * So the ID comes from Clerk here and replaces whatever the browser put in the body.
 */
export async function aiCore(req: NextRequest, path: string, body: Record<string, unknown>) {
  const { userId } = await auth();
  return fetch(`${process.env.AI_CORE_URL || "http://127.0.0.1:8000"}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Service-Key": process.env.SERVICE_KEY ?? "",
      "X-Client-IP": req.headers.get("x-real-ip") ?? "local", // set by Vercel, not by the browser
      ...(await shopperAuth()),
    },
    body: JSON.stringify({ ...body, clerkUserId: userId }),
  });
}
