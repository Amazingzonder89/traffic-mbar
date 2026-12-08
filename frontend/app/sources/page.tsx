import { ErrorView } from "@/components/report/States";
import { SourcesPage } from "@/components/report/SourcesPage";
import { getSources } from "@/lib/data";

export const metadata = { title: "Источники и новости" };
export const revalidate = 3600;

export default async function Sources() {
  const p = await getSources();
  if (!p) return <ErrorView />;
  return <SourcesPage p={p} />;
}
