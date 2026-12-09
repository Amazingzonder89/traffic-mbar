"use client";
import { ArrowRight, Sparkles } from "lucide-react";
import Link from "next/link";
import { COPY } from "@/lib/explain";
import { fmt, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { CityIndex } from "@/lib/types";
import { CityPicker } from "../ui/chrome";
import { Badge, Sparkline, Trend, cx } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { MarketCards } from "./MarketPage";
import { VietnamMap } from "./VietnamMap";

export function Landing({ idx }: { idx: CityIndex }) {
  const { t, lang } = usePrefs();
  const full = idx.cities.filter((c) => c.tier === "full");
  const rest = idx.cities.filter((c) => c.tier !== "full");
  const total = idx.cities.length;
  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <section className="grid items-start gap-8 pb-12 pt-10 lg:grid-cols-[1.05fr_0.95fr] lg:pt-14">
        <div className="flex flex-col gap-6">
          <h1 className="max-w-[20ch] text-4xl font-bold leading-[1.08] tracking-tight sm:text-[2.9rem]">{t.heroLanding}</h1>
          <p className="measure text-lg leading-8 text-muted text-pretty">{t.landingLead}</p>
          <div className="max-w-md"><CityPicker cities={idx.cities} /></div>
          <DataStatus generatedAt={idx.generated_at} staleAfterHours={30} dataMode={idx.data_mode} sources={[]} />
        </div>

        <div className="flex flex-col gap-4">
          <Link href="/country/" className="group rounded-xl bg-ink p-6 text-bg sm:p-7">
            <span className="flex items-center justify-between gap-3 text-sm opacity-80">{t.countryNow}<ArrowRight size={16} aria-hidden className="transition-transform group-hover:translate-x-0.5" /></span>
            <span className="mt-2 flex flex-wrap items-baseline gap-x-4">
              <span className="text-5xl font-bold tracking-tight num">{fmt.compact(idx.country.forecast_30d, lang)}</span>
              <span className={cx("text-lg font-semibold num", (idx.country.yoy_pct ?? 0) >= 0 ? "text-[rgb(var(--c1))]" : "text-[rgb(var(--negative))]")}>
                {fmt.pct(idx.country.yoy_pct, lang, 1)} <span className="text-sm font-normal opacity-80">{t.vsLastYear}</span></span>
            </span>
          </Link>
          {idx.upcoming && idx.upcoming.length > 0 && (
            <section aria-labelledby="up-title" className="rounded-xl border border-line bg-surface p-5 sm:p-6">
              <h2 id="up-title" className="flex items-center gap-2 font-semibold"><Sparkles size={16} className="text-lantern" aria-hidden />{t.upcomingTitle}</h2>
              <ul className="mt-3 divide-y divide-line">
                {idx.upcoming.slice(0, 5).map((e) => (
                  <li key={e.id} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-3 py-2.5 text-sm">
                    <span className="font-semibold num">{tr(e.when, lang)}</span>
                    <span className="min-w-0">
                      <span className="block font-medium text-pretty">{tr(e.name, lang)}</span>
                      <span className="text-xs text-muted">
                        {e.cities.length >= total ? t.allCities : e.cities.map((c, i) => <span key={c.iata}>{i > 0 && ", "}<Link href={`/${c.iata}/`} className="hover:text-ink hover:underline">{tr(c.name, lang)}</Link></span>)}
                        {e.extra >= 500 && <span className="ml-2 font-medium text-warning">{t.extraPeople(fmt.approx(e.extra, lang))}</span>}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </section>

      <section aria-labelledby="dest-title" className="grid gap-8 border-t border-line pt-10 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div>
          <h2 id="dest-title" className="text-2xl font-bold">{t.popular}</h2>
          <ul className="mt-5 divide-y divide-line rounded-lg border border-line bg-surface">
            {[...full, ...rest].map((c) => (
              <li key={c.iata}>
                <Link href={`/${c.iata}/`} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 px-4 py-3.5 hover:bg-sunken/60 sm:grid-cols-[minmax(0,1.3fr)_7rem_minmax(0,1fr)_6rem]">
                  <span className="min-w-0">
                    <span className="text-base font-semibold">{tr(c.name, lang)}</span>{" "}
                    {lang !== "vi" && <span className="text-sm text-muted">{c.name.vi}</span>}
                  </span>
                  <span className="hidden sm:block"><Sparkline values={c.spark} estimate={c.tier !== "full"} /></span>
                  <span className="col-span-2 row-start-2 text-sm text-muted sm:col-span-1 sm:row-start-auto">
                    {c.tier === "full" ? <>{t.forecast30} <span className="num font-semibold text-ink">{fmt.compact(c.forecast_30d, lang)}</span></>
                      : <Badge tone="estimate">{t.noForecast}</Badge>}
                  </span>
                  <span className="justify-self-end text-sm">
                    {c.tier === "full" ? <Trend value={c.yoy_pct}><span className="font-semibold">{fmt.pct(c.yoy_pct, lang, 1)}</span></Trend>
                      : <span className="text-muted num">{fmt.compact(c.last_12m, lang)}</span>}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
        <div className="mx-auto w-full max-w-[360px] lg:pt-12"><VietnamMap cities={idx.cities} /></div>
      </section>

      {idx.markets && idx.markets.length > 0 && (
        <section aria-labelledby="mk-title" className="mt-14 border-t border-line pt-10">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 id="mk-title" className="text-2xl font-bold">{t.marketsTeaser}</h2>
            <Link href="/markets/" className="inline-flex items-center gap-1 text-sm font-medium text-accent-ink hover:underline">{t.navMarkets}<ArrowRight size={14} aria-hidden /></Link>
          </div>
          <MarketCards rows={idx.markets} className="mt-5" />
        </section>
      )}

      <HowItWorks />
    </div>
  );
}

function HowItWorks() {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const steps = [[c.step1, c.step1b], [c.step2, c.step2b], [c.step3, c.step3b], [c.step4, c.step4b]];
  return (
    <section aria-labelledby="how-title" className="mt-14 border-t border-line pt-10">
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="how-title" className="text-2xl font-bold">{c.howItWorks}</h2>
        <Link href="/sources/" className="inline-flex items-center gap-1 text-sm font-medium text-accent-ink hover:underline">{c.seeSources}<ArrowRight size={14} aria-hidden /></Link>
      </div>
      {/* a real sequence: collect → model → adjust → explain */}
      <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map(([title, body], i) => (
          <li key={title} className="rounded-lg border border-line bg-surface p-5">
            <span className="flex h-8 w-8 items-center justify-center rounded-pill bg-accent text-sm font-bold text-on-accent num">{i + 1}</span>
            <h3 className="mt-3 text-lg font-semibold">{title}</h3>
            <p className="mt-1.5 text-sm leading-relaxed text-muted text-pretty">{body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
