import { Showcase } from "@/components/report/Showcase";
import { getReport } from "@/lib/data";
export const metadata = { title: "Компоненты" };
export default async function Page() { return <Showcase sample={await getReport("CXR")} />; }
