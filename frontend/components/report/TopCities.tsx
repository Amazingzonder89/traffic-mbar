"use client";
import Link from "next/link";
import { fmt, pick } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { Badge, Card, Sparkline, Trend } from "../ui/primitives";

/** Top-10 cities: bar = 12-month volume (magnitude), sparkline = shape, value text in ink. */
export function TopCities({ r }: { r: Report }) {
  const { t, lang } = usePrefs();
  const list = r.top_cities ?? [];
  const max = Math.max(...list.map((c) => c.last_12m), 1);
  return (
    <Card className="mt-6 p-4 sm:p-6">
      <h2 className="mb-1 text-lg font-semibold">{t.topCities}</h2>
      <p className="mb-4 text-sm text-muted">{pick(lang, "Все прибытия (международные и внутренние).", "All arrivals (international and domestic).", "Toàn bộ lượt khách (quốc tế và nội địa).")}</p>
      <ol className="flex flex-col">
        {list.map((c, i) => (
          <li key={c.iata} className="border-t border-line first:border-t-0">
            <Link href={`/${c.iata}/`} className="grid grid-cols-[1.5rem_minmax(0,9rem)_1fr_auto] items-center gap-3 py-2.5 text-sm hover:bg-sunken/50 sm:grid-cols-[1.5rem_10rem_1fr_6rem_5rem_6rem]">
              <span className="num text-muted">{i + 1}</span>
              <span className="truncate font-medium">{c.name[lang]}</span>
              <span className="h-3 rounded-r-sm bg-sunken" aria-hidden><span className="block h-3 rounded-r-sm bg-s1" style={{ width: `${(c.last_12m / max) * 100}%` }} /></span>
              <span className="num text-right">{fmt.compact(c.last_12m, lang)}</span>
              <span className="hidden sm:block"><Sparkline values={c.spark} width={72} height={22} estimate={c.estimate} /></span>
              <span className="hidden justify-self-end sm:block">{c.estimate ? <Badge tone="estimate" title={t.estimateTip}>{t.estimate}</Badge> : <Trend value={c.yoy_pct}>{fmt.pct(c.yoy_pct, lang, 1)}</Trend>}</span>
            </Link>
          </li>
        ))}
      </ol>
    </Card>
  );
}
