import { Suspense } from "react";
import { Compare } from "@/components/report/Compare";
import { getIndex } from "@/lib/data";

export const metadata = { title: "Сравнение городов" };

export default async function ComparePage() {
  const idx = await getIndex();
  return <Suspense><Compare cities={idx?.cities ?? []} /></Suspense>;
}
