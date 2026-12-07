"use client";
import Link from "next/link";
import { fmt } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { CityIndex } from "@/lib/types";
import { CityPicker } from "../ui/chrome";
import { Badge, Sparkline, Trend } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { VietnamMap } from "./VietnamMap";

export function Landing({ idx }: { idx: CityIndex }) {
  const { t, lang } = usePrefs();
  const full = idx.cities.filter((c) => c.tier === "full");
  const rest = idx.cities.filter((c) => c.tier !== "full");
  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <section className="grid items-start gap-10 pb-12 pt-10 lg:grid-cols-[1.1fr_0.9fr] lg:pt-16">
        <div className="flex flex-col gap-6 lg:sticky lg:top-24">
          <h1 className="max-w-[19ch] text-3xl font-semibold leading-tight sm:text-4xl sm:leading-[1.05]">{t.heroLanding}</h1>
          <p className="measure text-lg leading-8 text-muted text-pretty">{t.landingLead}</p>
          <div className="max-w-md"><CityPicker cities={idx.cities} /></div>
          <Link href="/country/" className="group flex max-w-md items-center justify-between gap-4 rounded-lg border border-line bg-surface px-5 py-4 hover:border-ink/30">
            <span>
              <span className="block text-sm text-muted">{t.navCountry}, {t.forecast30}</span>
              <span className="font-display text-xl font-semibold num">{fmt.compact(idx.country.forecast_30d, lang)}</span>
              <span className="text-sm text-muted"> {lang === "ru" ? "междунар. прибытий" : "intl arrivals"}</span>
            </span>
            <Trend value={idx.country.yoy_pct}><span className="text-sm font-medium">{fmt.pct(idx.country.yoy_pct, lang, 1)}</span></Trend>
          </Link>
          <DataStatus generatedAt={idx.generated_at} staleAfterHours={30} dataMode={idx.data_mode} sources={[]} />
        </div>
        <div className="mx-auto w-full max-w-[420px]"><VietnamMap cities={idx.cities} /></div>
      </section>

      <section aria-labelledby="dest-title" className="border-t border-line pt-10">
        <h2 id="dest-title" className="mb-6 text-xl font-semibold">{t.popular}</h2>
        <ul className="divide-y divide-line border-y border-line">
          {[...full, ...rest].map((c) => (
            <li key={c.iata}>
              <Link href={`/${c.iata}/`} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 px-1 py-4 hover:bg-surface sm:grid-cols-[minmax(0,1.3fr)_7rem_minmax(0,1fr)_6rem] sm:px-3">
                <span className="min-w-0">
                  <span className="font-display text-lg font-semibold">{c.name[lang]}</span>{" "}
                  <span className="text-sm text-muted">{c.name.vi}</span>
                </span>
                <span className="hidden sm:block"><Sparkline values={c.spark} estimate={c.tier !== "full"} /></span>
                <span className="col-span-2 row-start-2 text-sm text-muted sm:col-span-1 sm:row-start-auto">
                  {c.tier === "full" ? <>{t.forecast30} <span className="num font-medium text-ink">{fmt.compact(c.forecast_30d, lang)}</span></>
                    : <Badge tone="estimate">{t.noForecast}</Badge>}
                </span>
                <span className="justify-self-end text-sm">
                  {c.tier === "full" ? <Trend value={c.yoy_pct}><span className="font-medium">{fmt.pct(c.yoy_pct, lang, 1)}</span></Trend>
                    : <span className="text-muted num">{fmt.compact(c.last_12m, lang)}</span>}
                </span>
              </Link>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-muted">{lang === "ru" ? "Справа — изменение прогноза на 30 дней к тому же периоду прошлого года; для городов без прогноза — прибытия за 12 месяцев." : "Right column: 30-day forecast vs the same period last year; for cities without a forecast — arrivals over 12 months."}</p>
      </section>
    </div>
  );
}
