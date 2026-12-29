import { NextRequest, NextResponse } from "next/server";
import { aiCore } from "@/lib/server";

export async function POST(req: NextRequest) {
  try {
    const res = await aiCore(req, "/ai/vto/generate", await req.json());
    return NextResponse.json(await res.json(), { status: res.status });
  } catch (err) {
    console.error("AI core request failed:", err);
    return NextResponse.json({ ok: false, error: "The assistant is unavailable right now." }, { status: 502 });
  }
}
