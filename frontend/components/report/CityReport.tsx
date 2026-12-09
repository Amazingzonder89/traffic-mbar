"use client";
import { AlertTriangle, Info } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { COPY } from "@/lib/explain";
import { fmt, pick, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { Bridge } from "../charts/Bridge";
import { FlightsByCountry, FlightsDaily } from "../charts/FlightsCharts";
import { ForecastChart, ForecastLegend } from "../charts/ForecastChart";
import { SeasonHeatmap } from "../charts/SeasonHeatmap";
import { Block } from "../ui/Block";
import { Crumbs } from "../ui/chrome";
import { EmptyState, SegmentedControl, Trend, cx } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { AnswerCard, KpiRow, TodoList } from "./Answer";
import { Drivers } from "./Blocks";
import { CrowdCalendar } from "./CrowdCalendar";
import { EventsSection, ReportSources } from "./Events";
import { HappeningsBlock } from "./Happenings";
import { HistoryExplorer, MarketYears } from "./HistoryExplorer";
import { MarketsPanel, SignalDrivers } from "./Markets";

type H = "7" | "30" | "90";
const CHAPTERS = ["answer", "calendar", "happenings", "markets", "why", "history", "news", "sources"] as const;
type Ch = (typeof CHAPTERS)[number];

export function CityReport({ r, children }: { r: Report; children?: React.ReactNode }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  const [hz, setHz] = useState<H>("30");
  const [showLY, setShowLY] = useState(true);
  const [hl, setHl] = useState<string | null>(null);
  const headRef = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  const [active, setActive] = useState<Ch>("answer");
  const name = tr(r.city.name, lang);
  const h = r.horizons?.[hz];
  const isCountry = r.kind === "country";
  const titles: Record<Ch, string> = {
    answer: c.chapters.forecast, calendar: t.crowdTitle, happenings: t.happTitle, markets: c.chapters.markets,
    why: c.chapters.why, history: c.chapters.history, news: c.chapters.events, sources: c.chapters.sources,
  };
  const chapters = CHAPTERS.filter((x) => x === "answer" || x === "why" || x === "calendar" ? !!h
    : x === "markets" ? !!r.markets?.items.length : x === "history" ? !!r.history : x === "happenings" ? !!r.happenings : true);

  useEffect(() => {
    const el = headRef.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setStuck(!e.isIntersecting), { rootMargin: "-56px 0px 0px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  useEffect(() => {
    const els = chapters.map((id) => document.getElementById(`ch-${id}`)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver((es) => {
      const vis = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (vis[0]) setActive(vis[0].target.id.slice(3) as Ch);
    }, { rootMargin: "-30% 0px -60% 0px" });
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [chapters.join()]); // eslint-disable-line react-hooks/exhaustive-deps

  const hzOptions = (["7", "30", "90"] as H[]).map((v) => ({ value: v, label: t[`d${v}` as "d7"] }));
  const crumbs = isCountry ? [{ label: t.countryTitle }] : [{ href: "/country/", label: t.vietnam }, { label: name }];
  const go = (id: Ch) => document.getElementById(`ch-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={crumbs} /></div>

      {/* sticky bar once the heading scrolls away: city, number, period, chapters */}
      <div aria-hidden={!stuck} className={cx("fixed inset-x-0 top-[5.6rem] z-20 border-b border-line bg-bg/95 backdrop-blur transition-transform duration-base ease-tide xl:top-14",
        stuck ? "translate-y-0" : "-translate-y-[150%]")}>
        <div className="mx-auto flex max-w-page items-center gap-3 px-4 py-2 sm:px-6">
          <span className="font-semibold">{name}</span>
          {h && <span className="hidden text-sm sm:inline"><Trend direction={h.direction}>{tr(h.verdict, lang)}</Trend> <b className="num">{fmt.compact(h.point, lang)}</b></span>}
          {h && <div className="ml-auto"><SegmentedControl size="sm" label={t.horizon} value={hz} onChange={setHz} options={hzOptions} /></div>}
        </div>
        <nav aria-label={c.onThisPage} className="no-scrollbar mx-auto flex max-w-page gap-1 overflow-x-auto px-4 pb-2 sm:px-6">
          {chapters.map((id) => <button key={id} onClick={() => go(id)} aria-current={active === id}
            className={cx("whitespace-nowrap rounded-pill px-3 py-1 text-xs font-medium", active === id ? "bg-ink text-bg" : "text-muted hover:text-ink")}>{titles[id]}</button>)}
        </nav>
      </div>

      {/* ── Heading ───────────────────────────────────── */}
      <div ref={headRef} className="flex flex-wrap items-end justify-between gap-4 pb-6 pt-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{name}</h1>
          <p className="mt-1 text-sm text-muted">
            {isCountry ? t.countryLead : [lang !== "vi" ? r.city.name.vi : null, r.city.province].filter(Boolean).join(", ")}
          </p>
        </div>
        {h && <div className="flex flex-col items-start gap-1 sm:items-end">
          <span className="text-xs text-muted">{t.horizon}</span>
          <SegmentedControl label={t.horizon} value={hz} onChange={setHz} options={hzOptions} />
        </div>}
      </div>

      {/* ── Answer + what to do ──────────────────────── */}
      <section id="ch-answer" className="scroll-mt-36">
        {h ? (
          <>
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
              <AnswerCard r={r} h={h} hz={Number(hz) as 7 | 30 | 90} />
              <TodoList h={h} />
            </div>
            <div className="mt-4 flex flex-col gap-2 text-sm">
              <p className="measure text-pretty text-muted">{tr(h.summary, lang)}</p>
              {h.reliability.low && <p className="flex gap-2 text-warning"><AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />{t.lowReliability}</p>}
              <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} />
            </div>
          </>
        ) : (
          <div className="flex max-w-2xl flex-col gap-4">
            <EmptyState tone="partial" title={t.partialTitle} body={tr(r.partial_reason, lang)}
              action={<Link href="/country/" className="text-sm font-medium text-accent-ink hover:underline">{t.toCountry}</Link>} />
            <DataStatus generatedAt={r.generated_at} staleAfterHours={r.stale_after_hours} dataMode={r.data_mode} sources={r.sources} />
          </div>
        )}
      </section>

      {r.kpis && !isCountry && <div className="mt-4"><KpiRow r={r} /></div>}

      {h && (
        <Chapter id="calendar"><CrowdCalendar h={h} events={r.happenings?.items ?? []} /></Chapter>
      )}

      {r.happenings && (
        <Chapter id="happenings" title={titles.happenings}><HappeningsBlock data={r.happenings} hz={hz} sources={r.sources} /></Chapter>
      )}

      {r.markets && r.markets.items.length > 0 && (
        <Chapter id="markets" title={titles.markets}><MarketsPanel m={r.markets} risk={r.risk} hz={hz} sources={r.sources} /></Chapter>
      )}

      {h && (
        <Chapter id="why" title={titles.why}>
          <Block title={t.chartTitle} explain="forecast" sources={r.sources}
            lead={`${h.chart.unit === "per_day" ? t.chartPerDay : t.chartPerDayAvg}. ${t.disclaimer}`}
            actions={<label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={showLY} onChange={(e) => setShowLY(e.target.checked)} className="accent-[rgb(var(--accent))]" />{t.showLastYear}</label>}>
            <div key={hz} className="envelope-flash h-[320px] w-full"><ForecastChart h={h} horizon={Number(hz) as 7 | 30 | 90} showLastYear={showLY} highlightDate={hl} /></div>
            <div className="mt-3 text-xs text-muted"><ForecastLegend showLastYear={showLY} has95={hz === "90"} /></div>
            <Reliability h={h} />
          </Block>
          {children}
          <div className="mt-6 grid gap-6 lg:grid-cols-[1.2fr_1fr]">
            <Block title={c.bridgeTitle} explain="bridge" sources={r.sources} lead={c.bridgeLead(fmt.compact(h.point, lang), fmt.compact(h.last_year, lang))}>
              <Bridge h={h} />
            </Block>
            <Drivers drivers={h.drivers} sources={r.sources}><SignalDrivers items={h.signal_drivers ?? []} /></Drivers>
          </div>
        </Chapter>
      )}

      {r.history && (
        <Chapter id="history" title={titles.history}>
          <HistoryExplorer r={r} />
          <MarketYears r={r} />
          {r.seasonality && (
            <Block title={c.seasonTitle} explain="season" sources={r.sources} className="mt-6"><SeasonHeatmap season={r.seasonality} /></Block>
          )}
          {r.flights && (
            <div className="mt-6 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
              <Block title={t.flightsDaily} explain="flights" sources={r.sources}
                lead={`${t.dataTo} ${fmt.date(r.flights.updated_to, lang, { day: "numeric", month: "long" })}. ${(["7", "30", "90"] as const).map((k) => `${t[`d${k}` as "d7"]}: ${fmt.int(r.flights!.totals[k].flights, lang)} (${fmt.pct(r.flights!.totals[k].yoy_pct, lang)})`).join("; ")}`}>
                <div className="h-[240px]"><FlightsDaily f={r.flights} /></div>
              </Block>
              <Block title={t.flightsCountries} explain="flights" sources={r.sources}><FlightsByCountry f={r.flights} /></Block>
            </div>
          )}
        </Chapter>
      )}

      <Chapter id="news" title={titles.news}><EventsSection r={r} onHover={setHl} /></Chapter>
      <Chapter id="sources" title={titles.sources}><ReportSources r={r} /></Chapter>
    </div>
  );
}

function Chapter({ id, title, children }: { id: Ch; title?: string; children: React.ReactNode }) {
  return (
    <section id={`ch-${id}`} aria-labelledby={title ? `h-${id}` : undefined} className="scroll-mt-36 pt-12 lg:scroll-mt-28">
      {title && <h2 id={`h-${id}`} className={cx(id === "happenings" ? "sr-only" : "mb-5 text-2xl font-bold tracking-tight")}>{title}</h2>}
      {children}
    </section>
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
      {h.reliability.ensemble && <span>{pick(lang, "Модели", "Models", "Mô hình")}: Prophet {fmt.dec(h.reliability.ensemble.prophet * 100, lang, 0)}%, {pick(lang, "сезонная", "seasonal", "mùa vụ")} {fmt.dec(h.reliability.ensemble.snaive * 100, lang, 0)}%</span>}
      {(h.reliability.live_n ?? 0) > 0 && <span>{pick(lang, "Ошибка прошлых прогнозов", "Error of past forecasts", "Sai số của các dự báo trước")} {fmt.dec(h.reliability.live_mape, lang, 1)}% (n={h.reliability.live_n})</span>}
      {!h.reliability.calibrated && <span>{t.notCalibrated}</span>}
      <span className="inline-flex items-center gap-1"><Info size={12} aria-hidden /><Link href="/about/" className="text-accent-ink hover:underline">{t.navAbout}</Link></span>
    </div>
  );
}
