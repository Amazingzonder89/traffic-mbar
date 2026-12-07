"use client";
import { AlertTriangle, Info } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { fmt } from "@/lib/i18n";
import { useCountUp } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { ChartFrame, DataTable } from "../charts/ChartFrame";
import { FlightsByCountry, FlightsDaily } from "../charts/FlightsCharts";
import { ForecastChart, ForecastLegend } from "../charts/ForecastChart";
import { HistoryChart, HistoryLegend } from "../charts/HistoryChart";
import { SeasonHeatmap } from "../charts/SeasonHeatmap";
import { Crumbs } from "../ui/chrome";
import { Badge, Button, Card, EmptyState, InfoTip, KpiStat, SegmentedControl, Trend, cx } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { Drivers, EventsFeed, Meaning } from "./Blocks";
import { MarketsPanel, SignalDrivers } from "./Markets";
import { TideGauge } from "./TideGauge";

type H = "7" | "30" | "90";

export function CityReport({ r, children }: { r: Report; children?: React.ReactNode }) {
  const { t, lang } = usePrefs();
  const [hz, setHz] = useState<H>("30");
  const [showLY, setShowLY] = useState(true);
  const [hl, setHl] = useState<string | null>(null);
  const [tab, setTab] = useState<"season" | "flights" | "history">("season");
  const heroRef = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  useEffect(() => {
    const el = heroRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setStuck(!e.isIntersecting), { rootMargin: "-56px 0px 0px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  const name = r.city.name[lang];
  const h = r.horizons?.[hz];
  const isCountry = r.kind === "country";
  const hzOptions = (["7", "30", "90"] as H[]).map((v) => ({ value: v, label: t[`d${v}` as "d7"] }));
  const crumbs = isCountry ? [{ label: t.countryTitle }] : [{ href: "/country/", label: lang === "ru" ? "Вьетнам" : "Vietnam" }, { label: name }];
  const month = new Date().getMonth();
  const tabs = [
    { id: "season" as const, label: t.tabSeason, on: !!r.seasonality },
    { id: "flights" as const, label: t.tabFlights, on: !!r.flights },
    { id: "history" as const, label: t.tabHistory, on: !!r.history },
  ].filter((x) => x.on);

  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={crumbs} /></div>

      {/* Sticky city + horizon bar once the hero scrolls away (mobile & desktop) */}
      {h && (
        <div aria-hidden={!stuck} className={cx("fixed inset-x-0 top-[5.6rem] lg:top-14 z-20 border-b border-line bg-bg/95 backdrop-blur transition-transform duration-base ease-tide",
          stuck ? "translate-y-0" : "-translate-y-[150%]")}>
          <div className="mx-auto flex max-w-page items-center gap-3 px-4 py-2 sm:px-6">
            <span className="font-display font-semibold">{name}</span>
            <span className="hidden text-sm sm:inline"><Trend direction={h.direction}>{h.verdict[lang]} · {fmt.compact(h.point, lang)}</Trend></span>
            <div className="ml-auto"><SegmentedControl size="sm" label={t.horizon} value={hz} onChange={setHz} options={hzOptions} /></div>
          </div>
        </div>
      )}

      {/* ── Hero ───────────────────────────────────────── */}
      <section ref={heroRef} aria-labelledby="hero-title" className={cx("grid gap-8 pb-8 pt-6 lg:gap-12 lg:pt-10", h && "lg:grid-cols-[1.15fr_1fr]")}>
        <div>
          <h1 id="hero-title" className="text-2xl font-semibold sm:text-3xl">
            {name} <span className="font-sans text-base font-normal text-muted">{isCountry ? "" : `${r.city.name.vi} · ${r.city.province}`}</span>
          </h1>
          {h ? <HeroFigure r={r} h={h} hz={Number(hz) as 7 | 30 | 90} /> : (
            <div className="mt-6 flex max-w-2xl flex-col gap-4"><EmptyState tone="partial" title={t.partialTitle} body={r.partial_reason?.[lang]}
              action={<Link href="/country/" className="text-sm font-medium text-accent-ink hover:underline">{t.toCountry}</Link>} />
              <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} /></div>
          )}
        </div>
        {h && <div className="flex flex-col gap-5 lg:pt-12">
          {h && <div className="flex flex-wrap items-center gap-3"><SegmentedControl label={t.horizon} value={hz} onChange={setHz} options={hzOptions} /></div>}
          {h && (
            <p className="measure text-base leading-relaxed text-pretty sm:text-lg sm:leading-8">
              {h.summary[lang]}
            </p>
          )}
          {h?.reliability.low && <p className="flex gap-2 text-sm text-warning"><AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />{t.lowReliability}</p>}
          <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} />
        </div>}
      </section>

      {/* ── KPI strip ──────────────────────────────────── */}
      {r.kpis && (
        <section aria-label="KPI" className="grid grid-cols-2 gap-x-6 border-y border-line lg:grid-cols-4 lg:divide-x lg:divide-line">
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
        </section>
      )}

      {/* ── Main chart ─────────────────────────────────── */}
      {h && (
        <div className="mt-8">
          <ChartFrame title={t.chartTitle} unit={h.chart.unit === "per_day" ? t.chartPerDay : t.chartPerDayAvg} height={340}
            actions={<label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={showLY} onChange={(e) => setShowLY(e.target.checked)} className="accent-[rgb(var(--accent))]" />{t.showLastYear}</label>}
            table={<DataTable head={[t.period, t.actual, t.forecast, t.band80, t.lastYear]} rows={h.chart.points.map((p) => [
              p.t, fmt.int(p.actual, lang), fmt.int(p.forecast, lang), p.lo80 != null ? `${fmt.int(p.lo80, lang)}–${fmt.int(p.hi80, lang)}` : "—", fmt.int(p.last_year, lang)])} />}
            footnote={<div className="flex flex-wrap items-center justify-between gap-3"><ForecastLegend showLastYear={showLY} has95={hz === "90"} />
              <span className="inline-flex items-center gap-1"><Info size={12} aria-hidden />{t.disclaimer}</span></div>}>
            <div key={hz} className="envelope-flash h-full"><ForecastChart h={h} horizon={Number(hz) as 7 | 30 | 90} showLastYear={showLY} highlightDate={hl} /></div>
          </ChartFrame>
        </div>
      )}

      {/* ── Drivers + meaning ──────────────────────────── */}
      {h && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <Drivers drivers={h.drivers}><SignalDrivers items={h.signal_drivers ?? []} /></Drivers>
          <Meaning h={h} />
        </div>
      )}

      {children}

      {r.markets && r.markets.items.length > 0 && <MarketsPanel m={r.markets} risk={r.risk} hz={hz} />}

      {/* ── Events ─────────────────────────────────────── */}
      <section className="mt-12" aria-labelledby="events-title">
        <div className="mb-4 flex items-baseline justify-between gap-3">
          <h2 id="events-title" className="text-xl font-semibold">{t.events}</h2>
          {r.news.some((n) => n.demo) && <Badge tone="demo" title={t.demoTip}>{t.demo}</Badge>}
        </div>
        <EventsFeed news={r.news} onHover={setHl} />
      </section>

      {/* ── Progressive disclosure: deeper data ────────── */}
      {tabs.length > 0 && (
        <section className="mt-12" aria-labelledby="deeper-title">
          <h2 id="deeper-title" className="mb-4 text-xl font-semibold">{t.deeper}</h2>
          <div role="tablist" aria-label={t.deeper} className="mb-4 flex gap-1 border-b border-line">
            {tabs.map((x) => (
              <button key={x.id} role="tab" id={`tab-${x.id}`} aria-selected={tab === x.id} aria-controls={`panel-${x.id}`} onClick={() => setTab(x.id)}
                onKeyDown={(e) => {
                  const i = tabs.findIndex((z) => z.id === tab);
                  if (e.key === "ArrowRight") setTab(tabs[(i + 1) % tabs.length].id);
                  if (e.key === "ArrowLeft") setTab(tabs[(i - 1 + tabs.length) % tabs.length].id);
                }}
                tabIndex={tab === x.id ? 0 : -1}
                className={cx("-mb-px border-b-2 px-4 py-2 text-sm font-medium transition-colors duration-fast", tab === x.id ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink")}>
                {x.label}
              </button>
            ))}
          </div>
          <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
            {tab === "season" && r.seasonality && (
              <Card className="p-4 sm:p-6"><h3 className="mb-4 text-lg font-semibold">{t.seasonTitle}</h3><SeasonHeatmap season={r.seasonality} /></Card>
            )}
            {tab === "flights" && r.flights && (
              <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
                <ChartFrame title={t.flightsDaily} unit={`${t.dataTo} ${fmt.date(r.flights.updated_to, lang, { day: "numeric", month: "long" })}`} height={240}
                  table={<DataTable head={[t.period, lang === "ru" ? "Рейсы" : "Flights"]} rows={r.flights.daily.map((d) => [d.t, d.flights])} />}
                  footnote={<span>{(["7", "30", "90"] as const).map((k) => `${k} ${lang === "ru" ? "дн." : "d"}: ${fmt.int(r.flights!.totals[k].flights, lang)} (${fmt.pct(r.flights!.totals[k].yoy_pct, lang)})`).join("   ")}</span>}>
                  <FlightsDaily f={r.flights} />
                </ChartFrame>
                <Card className="p-4 sm:p-6"><h3 className="mb-4 text-lg font-semibold">{t.flightsCountries}</h3><FlightsByCountry f={r.flights} /></Card>
              </div>
            )}
            {tab === "history" && r.history && (
              <ChartFrame title={t.historyTitle} unit={r.history.cagr ? `${t.cagr} ${r.history.cagr.from}–${r.history.cagr.to}: ${fmt.pct(r.history.cagr.pct, lang, 1)}` : undefined}
                height={300} footnote={<HistoryLegend intlOnly={isCountry} />}
                table={<DataTable head={[t.period, t.intl, t.dom]} rows={r.history.monthly.map((m) => [m.period + (m.estimate ? "*" : ""), fmt.int(m.international, lang), fmt.int(m.domestic, lang)])} />}>
                <HistoryChart rows={r.history.monthly} intlOnly={isCountry} />
              </ChartFrame>
            )}
          </div>
        </section>
      )}

      {/* reliability + method footer of the report */}
      {h && (
        <p className="mt-10 flex flex-wrap items-center gap-2 text-xs text-muted">
          {t.reliability}: {t.mape} {h.reliability.mape != null ? `${fmt.dec(h.reliability.mape, lang, 1)}%` : "—"}
          {!h.reliability.calibrated && <span>· {t.notCalibrated}</span>}
          {h.reliability.ensemble && <span>· {lang === "ru" ? "ансамбль" : "ensemble"}: Prophet {fmt.dec(h.reliability.ensemble.prophet * 100, lang, 0)}% / {lang === "ru" ? "сезонная модель" : "seasonal model"} {fmt.dec(h.reliability.ensemble.snaive * 100, lang, 0)}%</span>}
          {(h.reliability.live_n ?? 0) > 0 && <span>· {lang === "ru" ? "ошибка прошлых прогнозов" : "error of past forecasts"} {fmt.dec(h.reliability.live_mape, lang, 1)}% (n={h.reliability.live_n})</span>}
          <InfoTip content={t.disclaimer} />
          <Link href="/about/" className="text-accent-ink hover:underline">{t.navAbout}</Link>
        </p>
      )}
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
