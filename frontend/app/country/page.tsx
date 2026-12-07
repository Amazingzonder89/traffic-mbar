import { CityReport } from "@/components/report/CityReport";
import { TopCities } from "@/components/report/TopCities";
import { ErrorView } from "@/components/report/States";
import { getReport } from "@/lib/data";

export const metadata = { title: "Вьетнам — международные прибытия" };
export const revalidate = 3600;

export default async function Country() {
  const r = await getReport("VN");
  if (!r) return <ErrorView />;
  return <CityReport r={r}><TopCities r={r} /></CityReport>;
}
