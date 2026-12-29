// frontend/src/app/api/agent-dev/cart-add/route.ts
// Direct cart add endpoint for confirmed cart proposals
import { NextRequest, NextResponse } from "next/server";
import { aiCore } from "@/lib/server";

export async function POST(req: NextRequest) {
  try {
    const res = await aiCore(req, "/ai/agent/cart_add", await req.json());

    const data = await res.json().catch(() => ({}));
    return NextResponse.json(data, { status: res.status });
  } catch (err) {
    console.error("Error in /api/agent-dev/cart-add:", err);
    return NextResponse.json(
      { error: "Internal error adding to cart." },
      { status: 500 },
    );
  }
}
