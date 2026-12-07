import { Landing } from "@/components/report/Landing";
import { ErrorView } from "@/components/report/States";
import { getIndex } from "@/lib/data";

export default async function Home() {
  const idx = await getIndex();
  if (!idx) return <ErrorView />;
  return <Landing idx={idx} />;
}
