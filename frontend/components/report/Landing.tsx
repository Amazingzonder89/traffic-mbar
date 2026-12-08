"use client";
import Link from "next/link";
import { fmt } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { CityIndex } from "@/lib/types";
import { CityPicker } from "../ui/chrome";
import { Badge, Sparkline, Trend } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { VietnamMap } from "./VietnamMap";
import { COPY } from "@/lib/explain";
import { ArrowRight } from "lucide-react";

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

      <HowItWorks />
    </div>
  );
}

function HowItWorks() {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const steps = [[c.step1, c.step1b], [c.step2, c.step2b], [c.step3, c.step3b], [c.step4, c.step4b]];
  return (
    <section aria-labelledby="how-title" className="mt-16 border-t border-line pt-10">
      <div className="mb-8 flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="how-title" className="text-xl font-semibold">{c.howItWorks}</h2>
        <Link href="/sources/" className="inline-flex items-center gap-1 text-sm font-medium text-accent-ink hover:underline">{c.seeSources}<ArrowRight size={14} aria-hidden /></Link>
      </div>
      {/* a real sequence: data flows left to right, the tide line joins the steps */}
      <ol className="relative grid gap-8 sm:grid-cols-2 lg:grid-cols-4 lg:gap-6">
        <svg className="pointer-events-none absolute left-0 right-0 top-[1.1rem] hidden h-3 w-full lg:block" preserveAspectRatio="none" viewBox="0 0 400 12" aria-hidden>
          <path d="M0 6 Q 12.5 0 25 6 T 50 6 T 75 6 T 100 6 T 125 6 T 150 6 T 175 6 T 200 6 T 225 6 T 250 6 T 275 6 T 300 6 T 325 6 T 350 6 T 375 6 T 400 6"
            fill="none" stroke="rgb(var(--accent) / .35)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        </svg>
        {steps.map(([title, body], i) => (
          <li key={title} className="relative">
            <span className="relative z-10 flex h-9 w-9 items-center justify-center rounded-pill border border-accent/40 bg-bg font-display text-base font-semibold text-accent-ink num">{i + 1}</span>
            <h3 className="mt-4 text-lg font-semibold">{title}</h3>
            <p className="mt-1.5 text-sm leading-relaxed text-muted text-pretty">{body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
