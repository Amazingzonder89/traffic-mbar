import { MarketsIndex } from "@/components/report/MarketPage";
import { ErrorView } from "@/components/report/States";
import { getIndex } from "@/lib/data";

export const metadata = { title: "Страны гостей" };
export const revalidate = 3600;

export default async function Markets() {
  const idx = await getIndex();
  if (!idx?.markets) return <ErrorView />;
  return <MarketsIndex rows={idx.markets} />;
}
