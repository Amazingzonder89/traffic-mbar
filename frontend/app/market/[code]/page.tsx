import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { MarketPage } from "@/components/report/MarketPage";
import { MARKET_CODES, getMarket } from "@/lib/data";

export const dynamicParams = false;
export const revalidate = 3600;

export function generateStaticParams() {
  return MARKET_CODES.map((code) => ({ code }));
}

export async function generateMetadata({ params }: { params: Promise<{ code: string }> }): Promise<Metadata> {
  const m = await getMarket((await params).code);
  return { title: m ? `${m.name.ru} — гости во Вьетнаме` : "Страна не найдена" };
}

export default async function Market({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  if (!MARKET_CODES.includes(code.toUpperCase())) notFound();
  const m = await getMarket(code);
  if (!m) notFound();
  return <MarketPage m={m} />;
}
