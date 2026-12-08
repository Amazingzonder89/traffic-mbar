"use client";
import { AlertTriangle, ChevronDown, Info } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { fmt } from "@/lib/i18n";
import { useCountUp } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { FlightsByCountry, FlightsDaily } from "../charts/FlightsCharts";
import { ForecastChart, ForecastLegend } from "../charts/ForecastChart";
import { Bridge } from "../charts/Bridge";
import { COPY } from "@/lib/explain";
import { Block, ExplainPanel } from "../ui/Block";
import { HistoryExplorer, MarketYears } from "./HistoryExplorer";
import { EventsSection, ReportSources } from "./Events";
import { SeasonHeatmap } from "../charts/SeasonHeatmap";
import { Crumbs } from "../ui/chrome";
import { EmptyState, KpiStat, SegmentedControl, Trend, cx } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { Drivers, Meaning } from "./Blocks";
import { MarketsPanel, SignalDrivers } from "./Markets";
import { TideGauge } from "./TideGauge";

type H = "7" | "30" | "90";

const CHAPTERS = ["forecast", "why", "markets", "history", "events", "sources"] as const;
type Ch = (typeof CHAPTERS)[number];

export function CityReport({ r, children }: { r: Report; children?: React.ReactNode }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  const [hz, setHz] = useState<H>("30");
  const [showLY, setShowLY] = useState(true);
  const [hl, setHl] = useState<string | null>(null);
  const heroRef = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  const [active, setActive] = useState<Ch>("forecast");
  const name = r.city.name[lang];
  const h = r.horizons?.[hz];
  const isCountry = r.kind === "country";
  const chapters = CHAPTERS.filter((x) => x === "forecast" || x === "why" ? !!h : x === "markets" ? !!r.markets?.items.length : x === "history" ? !!r.history : true);
  useEffect(() => {
    const el = heroRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setStuck(!e.isIntersecting), { rootMargin: "-56px 0px 0px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  useEffect(() => {  // scrollspy: the chapter whose top passed 40% of the viewport
    const els = chapters.map((id) => document.getElementById(`ch-${id}`)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver((es) => {
      const vis = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (vis[0]) setActive(vis[0].target.id.slice(3) as Ch);
    }, { rootMargin: "-30% 0px -60% 0px" });
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [chapters.join()]); // eslint-disable-line react-hooks/exhaustive-deps
  const hzOptions = (["7", "30", "90"] as H[]).map((v) => ({ value: v, label: t[`d${v}` as "d7"] }));
  const crumbs = isCountry ? [{ label: t.countryTitle }] : [{ href: "/country/", label: lang === "ru" ? "Вьетнам" : "Vietnam" }, { label: name }];
  const month = new Date().getMonth();
  const go = (id: Ch) => document.getElementById(`ch-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={crumbs} /></div>

      {/* Sticky bar once the hero scrolls away: city, verdict, horizon, chapters (mobile/tablet) */}
      <div aria-hidden={!stuck} className={cx("fixed inset-x-0 top-[5.6rem] lg:top-14 z-20 border-b border-line bg-bg/95 backdrop-blur transition-transform duration-base ease-tide",
        stuck ? "translate-y-0" : "-translate-y-[150%]")}>
        <div className="mx-auto flex max-w-page items-center gap-3 px-4 py-2 sm:px-6">
          <span className="font-display font-semibold">{name}</span>
          {h && <span className="hidden text-sm sm:inline"><Trend direction={h.direction}>{h.verdict[lang]} · {fmt.compact(h.point, lang)}</Trend></span>}
          {h && <div className="ml-auto"><SegmentedControl size="sm" label={t.horizon} value={hz} onChange={setHz} options={hzOptions} /></div>}
        </div>
        <nav aria-label={c.onThisPage} className="no-scrollbar mx-auto flex max-w-page gap-1 overflow-x-auto px-4 pb-2 sm:px-6 xl:hidden">
          {chapters.map((id) => <button key={id} onClick={() => go(id)} aria-current={active === id}
            className={cx("whitespace-nowrap rounded-pill px-3 py-1 text-xs font-medium", active === id ? "bg-ink text-bg" : "text-muted hover:text-ink")}>{c.chapters[id]}</button>)}
        </nav>
      </div>

      {/* ── Hero ───────────────────────────────────────── */}
      <section ref={heroRef} aria-labelledby="hero-title" className={cx("grid gap-8 pb-8 pt-6 lg:gap-12 lg:pt-10", h && "lg:grid-cols-[1.15fr_1fr]")}>
        <div>
          <h1 id="hero-title" className="text-2xl font-semibold sm:text-3xl">
            {name} <span className="font-sans text-base font-normal text-muted">{isCountry ? (lang === "ru" ? "международные прибытия" : "international arrivals") : `${r.city.name.vi} · ${r.city.province}`}</span>
          </h1>
          {h ? <HeroFigure r={r} h={h} hz={Number(hz) as 7 | 30 | 90} /> : (
            <div className="mt-6 flex max-w-2xl flex-col gap-4"><EmptyState tone="partial" title={t.partialTitle} body={r.partial_reason?.[lang]}
              action={<Link href="/country/" className="text-sm font-medium text-accent-ink hover:underline">{t.toCountry}</Link>} />
              <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} /></div>
          )}
        </div>
        {h && <div className="flex flex-col gap-5 lg:pt-12">
          <div className="flex flex-wrap items-center gap-3"><SegmentedControl label={t.horizon} value={hz} onChange={setHz} options={hzOptions} /></div>
          <p className="measure text-base leading-relaxed text-pretty sm:text-lg sm:leading-8">{h.summary[lang]}</p>
          {h.reliability.low && <p className="flex gap-2 text-sm text-warning"><AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />{t.lowReliability}</p>}
          <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} />
        </div>}
      </section>

      {/* ── KPI strip ──────────────────────────────────── */}
      {r.kpis && (
        <section aria-label="KPI" className="relative border-y border-line">
          <div className="grid grid-cols-2 gap-x-6 lg:grid-cols-4 lg:divide-x lg:divide-line">
            {isCountry ? (
              <>
                <Kpi label={t.yoyMonth} value={fmt.pct(r.kpis.yoy_last_month_pct, lang, 1)} trend={r.kpis.yoy_last_month_pct} hint={r.history?.last_period} />
                <Kpi label={t.kpiSeason} value={fmt.dec(r.kpis.seasonal_index, lang)} hint={t.kpiSeasonHint(t.monthsFull[month])} />
                <Kpi label={t.cagr} value={fmt.pct(r.history?.cagr?.pct, lang, 1)} hint={r.history?.cagr ? `${r.history.cagr.from}–${r.history.cagr.to}` : ""} />
                <Kpi label={lang === "ru" ? "Городов в отчётах" : "Cities tracked"} value={`${r.kpis.full_cities} / ${r.kpis.cities_tracked}`} hint={lang === "ru" ? "с прогнозом / всего" : "with forecast / total"} />
              </>
            ) : (
              <>
                <Kpi label={t.kpiYoy} value={fmt.pct(r.kpis.yoy_30d_pct, lang, 1)} trend={r.kpis.yoy_30d_pct} hint={t.kpiYoyHint} />
                <Kpi label={t.kpiSeason} value={fmt.dec(r.kpis.seasonal_index, lang)} hint={t.kpiSeasonHint(t.monthsFull[month])} />
                <Kpi label={t.kpiAirport} value={r.kpis.airport_7d_yoy_pct == null ? "—" : fmt.pct(r.kpis.airport_7d_yoy_pct, lang, 1)}
                  trend={r.kpis.airport_7d_yoy_pct ?? undefined} hint={r.kpis.airport_7d_yoy_pct == null ? (lang === "ru" ? "аэропорт не подключён" : "airport not connected") : t.kpiAirportHint} />
                <Kpi label={t.kpiEvents} value={String(r.kpis.events_30d ?? 0)} hint={t.kpiEventsHint} />
              </>
            )}
          </div>
          <KpiExplain sources={r.sources} />
        </section>
      )}

      <div className="mt-10 xl:grid xl:grid-cols-[10rem_minmax(0,1fr)] xl:gap-10">
        {/* chapter rail (desktop) */}
        <aside className="hidden xl:block">
          <nav aria-label={c.onThisPage} className="sticky top-32">
            <p className="mb-2 text-xs text-muted">{c.onThisPage}</p>
            <ul className="flex flex-col">
              {chapters.map((id) => <li key={id}><button onClick={() => go(id)} aria-current={active === id}
                className="rail-link relative w-full py-1.5 pl-4 text-left text-sm text-muted transition-colors duration-fast hover:text-ink">{c.chapters[id]}</button></li>)}
            </ul>
            {h && <div className="mt-6 border-t border-line pt-4">
              <p className="mb-2 text-xs text-muted">{t.horizon}</p>
              <div className="flex flex-col gap-1">{hzOptions.map((o) => <button key={o.value} onClick={() => setHz(o.value)} aria-pressed={hz === o.value}
                className={cx("rounded-pill px-3 py-1 text-left text-sm num", hz === o.value ? "bg-surface font-medium text-ink shadow-lift" : "text-muted hover:text-ink")}>{o.label}</button>)}</div>
            </div>}
          </nav>
        </aside>

        <div className="min-w-0">
          {h && (
            <Chapter id="forecast" title={c.chapters.forecast}>
              <Block title={t.chartTitle} explain="forecast" sources={r.sources}
                lead={`${h.chart.unit === "per_day" ? t.chartPerDay : t.chartPerDayAvg}. ${lang === "ru" ? "Коридор — где поток окажется с вероятностью 80%." : "The band is where arrivals land with 80% probability."}`}
                actions={<label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted">
                  <input type="checkbox" checked={showLY} onChange={(e) => setShowLY(e.target.checked)} className="accent-[rgb(var(--accent))]" />{t.showLastYear}</label>}>
                <div key={hz} className="envelope-flash h-[340px] w-full"><ForecastChart h={h} horizon={Number(hz) as 7 | 30 | 90} showLastYear={showLY} highlightDate={hl} /></div>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-muted"><ForecastLegend showLastYear={showLY} has95={hz === "90"} />
                  <span className="inline-flex items-center gap-1"><Info size={12} aria-hidden />{t.disclaimer}</span></div>
                <Reliability h={h} />
              </Block>
              {children}
            </Chapter>
          )}

          {h && (
            <Chapter id="why" title={c.chapters.why}>
              <div className="grid gap-6 lg:grid-cols-[1.25fr_1fr]">
                <Block title={c.bridgeTitle} explain="bridge" sources={r.sources}
                  lead={c.bridgeLead(fmt.compact(h.point, lang), fmt.compact(h.last_year, lang))}>
                  <Bridge h={h} />
                </Block>
                <Meaning h={h} />
              </div>
              <div className="mt-6"><Drivers drivers={h.drivers} sources={r.sources}><SignalDrivers items={h.signal_drivers ?? []} /></Drivers></div>
            </Chapter>
          )}

          {r.markets && r.markets.items.length > 0 && (
            <Chapter id="markets" title={c.chapters.markets}><MarketsPanel m={r.markets} risk={r.risk} hz={hz} sources={r.sources} /></Chapter>
          )}

          {r.history && (
            <Chapter id="history" title={c.chapters.history}>
              <HistoryExplorer r={r} />
              <MarketYears r={r} />
              {r.seasonality && (
                <Block title={c.seasonTitle} explain="season" sources={r.sources} className="mt-6">
                  <SeasonHeatmap season={r.seasonality} />
                </Block>
              )}
              {r.flights && (
                <div className="mt-6 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
                  <Block title={t.flightsDaily} explain="flights" sources={r.sources} lead={`${t.dataTo} ${fmt.date(r.flights.updated_to, lang, { day: "numeric", month: "long" })}. ${(["7", "30", "90"] as const).map((k) => `${k} ${lang === "ru" ? "дн." : "d"}: ${fmt.int(r.flights!.totals[k].flights, lang)} (${fmt.pct(r.flights!.totals[k].yoy_pct, lang)})`).join(" · ")}`}>
                    <div className="h-[240px]"><FlightsDaily f={r.flights} /></div>
                  </Block>
                  <Block title={t.flightsCountries} explain="flights" sources={r.sources}><FlightsByCountry f={r.flights} /></Block>
                </div>
              )}
            </Chapter>
          )}

          <Chapter id="events" title={c.chapters.events}><EventsSection r={r} onHover={setHl} /></Chapter>
          <Chapter id="sources" title={c.chapters.sources}><ReportSources r={r} /></Chapter>
        </div>
      </div>
    </div>
  );
}

function Chapter({ id, title, children }: { id: Ch; title: string; children: React.ReactNode }) {
  return (
    <section id={`ch-${id}`} aria-labelledby={`h-${id}`} className="scroll-mt-36 pt-10 first:pt-0 lg:scroll-mt-28">
      <h2 id={`h-${id}`} className="mb-5 text-2xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function KpiExplain({ sources }: { sources: Report["sources"] }) {
  const { lang } = usePrefs();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(!open)} aria-expanded={open}
        className="absolute -bottom-3 right-0 inline-flex h-6 items-center gap-1 rounded-pill border border-line bg-bg px-2.5 text-[11px] text-muted hover:text-ink">
        {COPY[lang].howToRead}<ChevronDown size={12} aria-hidden className={cx("transition-transform", open && "rotate-180")} />
      </button>
      {open && <div className="pb-6"><ExplainPanel block="kpis" sources={sources} /></div>}
    </>
  );
}

function Reliability({ h }: { h: NonNullable<Report["horizons"]>["30"] }) {
  const { t, lang } = usePrefs();
  const m = h.reliability.mape;
  return (
    <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-line pt-4 text-xs text-muted">
      <span className="inline-flex items-center gap-2">
        {t.reliability}
        <span className="inline-flex gap-0.5" aria-hidden>{[0, 1, 2, 3, 4].map((i) => <span key={i} className={cx("h-2.5 w-1.5 rounded-pill",
          m != null && i < (m < 5 ? 5 : m < 10 ? 4 : m < 15 ? 3 : m < 25 ? 2 : 1) ? "bg-accent" : "bg-line")} />)}</span>
        <span className="text-ink">{t.mape} {m != null ? `${fmt.dec(m, lang, 1)}%` : "—"}</span>
      </span>
      {h.reliability.ensemble && <span>{lang === "ru" ? "Модели" : "Models"}: Prophet {fmt.dec(h.reliability.ensemble.prophet * 100, lang, 0)}% · {lang === "ru" ? "сезонная" : "seasonal"} {fmt.dec(h.reliability.ensemble.snaive * 100, lang, 0)}%</span>}
      {(h.reliability.live_n ?? 0) > 0 && <span>{lang === "ru" ? "Ошибка прошлых прогнозов" : "Error of past forecasts"} {fmt.dec(h.reliability.live_mape, lang, 1)}% (n={h.reliability.live_n})</span>}
      {!h.reliability.calibrated && <span>{t.notCalibrated}</span>}
      <Link href="/about/" className="ml-auto text-accent-ink hover:underline">{t.navAbout}</Link>
    </div>
  );
}

function Kpi(p: React.ComponentProps<typeof KpiStat>) {
  return <div className="lg:px-6 lg:first:pl-0"><KpiStat {...p} /></div>;
}

function HeroFigure({ r, h, hz }: { r: Report; h: NonNullable<Report["horizons"]>["30"]; hz: 7 | 30 | 90 }) {
  const { t, lang } = usePrefs();
  const n = useCountUp(h.point);
  const range = useMemo(() => `${fmt.date(h.start, lang)} – ${fmt.date(h.end, lang)}`, [h.start, h.end, lang]);
  const tone = h.direction === "up" ? "text-positive" : h.direction === "down" ? "text-negative" : "text-ink";
  return (
    <div className="mt-6 flex items-start gap-3 sm:gap-7">
      <TideGauge h={h} />
      <div className="min-w-0">
        <p className={cx("flex items-center gap-2 font-display text-3xl font-semibold leading-none sm:text-5xl", tone)}>
          <Trend direction={h.direction} size={28} />{h.verdict[lang]}
        </p>
        <p className="mt-4 font-display text-2xl font-medium num sm:text-4xl" aria-live="polite">
          {fmt.compact(n, lang)} <span className="text-xl text-muted sm:text-2xl">±{fmt.dec(h.halfwidth_pct, lang, 0)}%</span>
        </p>
        <p className="mt-1 text-sm text-muted">{r.kind === "country" ? t.intlArrivalsFor(hz) : t.arrivalsFor(hz)}, {range}</p>
        {h.signal_adjustment && Math.abs(h.signal_adjustment.pct) >= 0.5 && (
          <p className="mt-1 text-xs text-muted">{t.signalAdj}: <span className="num">{fmt.pct(h.signal_adjustment.pct, lang, 1)}</span> ({t.baseline} {fmt.compact(h.baseline_point, lang)})</p>
        )}
        <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <span><Trend value={h.yoy_pct}><b className="font-semibold">{fmt.pct(h.yoy_pct, lang, 1)}</b></Trend> <span className="text-muted">{t.vsLastYear}</span></span>
          <span><Trend value={h.vs_normal_pct}><b className="font-semibold">{fmt.pct(h.vs_normal_pct, lang, 1)}</b></Trend> <span className="text-muted">{t.vsNormal}</span></span>
        </div>
      </div>
    </div>
  );
}
