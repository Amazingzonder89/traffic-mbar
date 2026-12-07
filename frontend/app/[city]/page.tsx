import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CityReport } from "@/components/report/CityReport";
import { allScopes, getReport } from "@/lib/data";

// Static export requires false; in server mode new cities appear after the nightly frontend rebuild (see README).
export const dynamicParams = false;
export const revalidate = 3600;

export async function generateStaticParams() {
  return (await allScopes()).map((city) => ({ city }));
}

export async function generateMetadata({ params }: { params: Promise<{ city: string }> }): Promise<Metadata> {
  const r = await getReport((await params).city);
  return { title: r ? `${r.city.name.ru} — прогноз потока` : "Город не найден" };
}

export default async function CityPage({ params }: { params: Promise<{ city: string }> }) {
  const { city } = await params;
  if (!/^[A-Za-z]{3}$/.test(city)) notFound();
  const r = await getReport(city);
  if (!r) notFound();
  return <CityReport r={r} />;
}
