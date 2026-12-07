import { NextResponse } from "next/server";
import { allScopes, getReport } from "@/lib/data";

// Server mode: /data/:scope.json is rewritten here, so the API key stays on the server. ISR 1 h.
export const dynamic = "force-static";
export const revalidate = 3600;
export async function generateStaticParams() {
  return (await allScopes()).concat("VN").map((scope) => ({ scope }));
}

export async function GET(_: Request, { params }: { params: Promise<{ scope: string }> }) {
  const r = await getReport((await params).scope);
  if (!r) return NextResponse.json({ detail: "not found" }, { status: 404 });
  return NextResponse.json(r);
}
