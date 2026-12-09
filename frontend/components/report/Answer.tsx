"use client";
import { CalendarHeart, Check, Plane, TrendingUp } from "lucide-react";
import { dlabel, fmt, tr } from "@/lib/i18n";
import { useCountUp } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { Horizon, Report } from "@/lib/types";
import { Hint, Labeled } from "../ui/Hint";
import { Trend, cx } from "../ui/primitives";

/** The first thing on the page: how many people, the likely range, up or down, and why — in one card. */
export function AnswerCard({ r, h, hz }: { r: Report; h: Horizon; hz: 7 | 30 | 90 }) {
  const { t, lang } = usePrefs();
  const n = useCountUp(h.point);
  const tone = h.direction === "up" ? "text-positive" : h.direction === "down" ? "text-negative" : "text-ink";
  const chipBg = h.direction === "up" ? "bg-positive/10" : h.direction === "down" ? "bg-negative/10" : "bg-sunken";
  const why = [...(h.signal_drivers ?? []), ...h.drivers].filter((d) => Math.abs(d.pct) >= 0.5)
    .sort((a, b) => Math.abs(b.pct) - Math.abs(a.pct)).slice(0, 3);
  // range bar: scale from 0.8×lo95 to 1.1×hi95, last year as a tick
  const lo = Math.min(h.lo95, h.last_year ?? h.lo95) * 0.95, hi = Math.max(h.hi95, h.last_year ?? h.hi95) * 1.03;
  const x = (v: number) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;
  return (
    <section aria-label={t.forecast} className="rounded-xl border border-line bg-surface p-5 shadow-card sm:p-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <p className="flex items-center gap-2 text-base text-muted sm:text-lg">
          {r.kind === "country" ? t.intlArrivalsFor(hz).replace(/^./, (c) => c.toUpperCase()) : t.answerLead(hz)}
          <Hint text={t.hint.answer} />
        </p>
        <span className={cx("inline-flex items-center gap-1.5 rounded-pill px-3 py-1 text-sm font-semibold", chipBg, tone)}>
          <Trend direction={h.direction} size={16} />{tr(h.verdict, lang) ?? h.verdict.en}
          <Hint text={t.hint.verdict} align="end" />
        </span>
      </div>
      <p className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1" aria-live="polite">
        <span className="text-5xl font-bold leading-none tracking-tight num sm:text-6xl">{fmt.compact(n, lang)}</span>
        {r.kind !== "country" && <span className="text-xl font-medium text-muted">{t.people}</span>}
      </p>
      <p className="mt-2 text-sm text-muted">{fmt.date(h.start, lang, { day: "numeric", month: "long" })} – {fmt.date(h.end, lang, { day: "numeric", month: "long" })}</p>

      {/* likely range */}
      <div className="mt-6">
        <div className="relative h-9" aria-hidden>
          <div className="absolute inset-x-0 top-4 h-1 rounded-pill bg-sunken" />
          <div className="absolute top-3 h-3 rounded-pill bg-accent/20" style={{ left: x(h.lo95), width: `calc(${x(h.hi95)} - ${x(h.lo95)})` }} />
          <div className="absolute top-2.5 h-4 rounded-pill bg-accent/45" style={{ left: x(h.lo80), width: `calc(${x(h.hi80)} - ${x(h.lo80)})` }} />
          <div className="absolute top-1 h-7 w-1.5 -translate-x-1/2 rounded-pill bg-ink" style={{ left: x(h.point) }} />
          {h.last_year != null && <div className="absolute top-1.5 h-6 w-0 -translate-x-1/2 border-l-2 border-dashed border-muted" style={{ left: x(h.last_year) }} />}
        </div>
        <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <span>{t.likelyRange} <b className="num font-semibold">{fmt.compact(h.lo80, lang)}</b> {t.to} <b className="num font-semibold">{fmt.compact(h.hi80, lang)}</b></span>
          <Hint text={t.hint.range} />
          {h.last_year != null && <span className="inline-flex items-center gap-1.5 text-muted"><span className="inline-block h-3 border-l-2 border-dashed border-muted" aria-hidden />{t.lastYear}: <span className="num">{fmt.compact(h.last_year, lang)}</span></span>}
        </p>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 border-t border-line pt-4 text-sm sm:flex sm:gap-8">
        <div>
          <div className={cx("text-lg font-semibold num", (h.yoy_pct ?? 0) > 0 ? "text-positive" : (h.yoy_pct ?? 0) < 0 ? "text-negative" : "")}>
            <Trend value={h.yoy_pct}>{fmt.pct(h.yoy_pct, lang, 1)}</Trend></div>
          <Labeled className="text-muted" label={t.vsLastYear} hint={t.hint.yoy} />
        </div>
        <div>
          <div className={cx("text-lg font-semibold num", (h.vs_normal_pct ?? 0) > 0 ? "text-positive" : (h.vs_normal_pct ?? 0) < 0 ? "text-negative" : "")}>
            <Trend value={h.vs_normal_pct}>{fmt.pct(h.vs_normal_pct, lang, 1)}</Trend></div>
          <Labeled className="text-muted" label={t.vsNormal} hint={t.hint.normal} />
        </div>
      </div>

      {why.length > 0 && (
        <div className="mt-5">
          <p className="mb-2 text-sm font-semibold">{t.whyShort}</p>
          <ul className="flex flex-col gap-1.5">
            {why.map((d) => (
              <li key={d.key} className="flex items-start gap-2 text-sm">
                <span className={cx("mt-0.5 inline-flex min-w-[3.4rem] justify-end font-semibold num", d.pct > 0 ? "text-positive" : "text-negative")}>{fmt.pct(d.pct, lang, 1)}</span>
                <span className="text-pretty">{dlabel(d, lang)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

/** «Что делать заведению» — the plain checklist next to the answer. */
export function TodoList({ h }: { h: Horizon }) {
  const { t, lang } = usePrefs();
  const recs = tr(h.recommendations, lang) ?? h.recommendations.en;
  return (
    <section aria-labelledby="todo" className="rounded-xl bg-ink p-5 text-bg sm:p-7">
      <h2 id="todo" className="text-lg font-semibold">{t.meaning}</h2>
      <ul className="mt-4 flex flex-col gap-3">
        {recs.map((x, i) => (
          <li key={i} className="flex gap-3 text-[15px] leading-relaxed">
            <span className="mt-1 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-pill bg-bg/15"><Check size={13} aria-hidden /></span>
            <span className="text-pretty">{x}</span>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-xs opacity-70">{t.interpretationTip}</p>
    </section>
  );
}

/** Four small numbers with their comments. */
export function KpiRow({ r }: { r: Report }) {
  const { t, lang } = usePrefs();
  const k = r.kpis!;
  const month = new Date().getMonth();
  const items = [
    { icon: TrendingUp, label: t.kpiYoy, value: fmt.pct(k.yoy_30d_pct, lang, 1), trend: k.yoy_30d_pct, sub: t.kpiYoyHint, hint: t.hint.last30 },
    { icon: CalendarHeart, label: t.kpiSeason, value: fmt.dec(k.seasonal_index, lang), sub: t.kpiSeasonHint(t.monthsFull[month]), hint: t.hint.season },
    { icon: Plane, label: t.kpiAirport, value: k.airport_7d_yoy_pct == null ? "—" : fmt.pct(k.airport_7d_yoy_pct, lang, 1), trend: k.airport_7d_yoy_pct,
      sub: k.airport_7d_yoy_pct == null ? t.noData : t.kpiAirportHint, hint: t.hint.airport },
    { icon: CalendarHeart, label: t.kpiEvents, value: String(k.events_ahead_30 ?? 0), sub: t.kpiEventsHint, hint: t.hint.eventsKpi, events: true },
  ];
  return (
    <section aria-label="KPI" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {items.map((it) => (
        <div key={it.label} className="rounded-lg border border-line bg-surface p-4">
          <div className="flex items-center justify-between gap-2 text-sm text-muted">
            <span className="inline-flex items-center gap-1.5">{it.label}</span><Hint text={it.hint} align="end" />
          </div>
          <div className={cx("mt-2 text-2xl font-bold num", it.events ? "text-warning" : it.trend == null ? "" : it.trend > 0 ? "text-positive" : it.trend < 0 ? "text-negative" : "")}>
            {it.trend != null && it.value !== "—" ? <Trend value={it.trend}>{it.value}</Trend> : it.value}
          </div>
          <div className="mt-1 text-xs text-muted">{it.sub}</div>
        </div>
      ))}
    </section>
  );
}
