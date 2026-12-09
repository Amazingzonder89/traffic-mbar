"use client";
import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { fmt, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Happening, Happenings as H, SourceInfo } from "@/lib/types";
import { Block } from "../ui/Block";
import { Hint } from "../ui/Hint";
import { SegmentedControl, cx } from "../ui/primitives";
import { FLAG } from "./Markets";

type Filter = "all" | "city" | "home";
const LEVEL_TONE = { low: "bg-c1", medium: "bg-c2", high: "bg-lantern", very_high: "bg-negative" } as const;

/** «События и наплыв»: what happens in the chosen period, how much it matters, how many people it may add. */
export function HappeningsBlock({ data, hz, sources = [] }: { data: H; hz: "7" | "30" | "90"; sources?: SourceInfo[] }) {
  const { t, lang } = usePrefs();
  const [f, setF] = useState<Filter>("all");
  const [all, setAll] = useState(false);
  const items = useMemo(() => data.items.filter((x) => (all || x.horizons.includes(hz))
    && (f === "all" || (f === "home" ? x.kind === "market_holiday" : x.kind !== "market_holiday"))), [data, hz, f, all]);
  const extra = data.by_horizon[hz]?.extra_outside_forecast ?? 0;
  const byMonth = useMemo(() => {
    const m = new Map<string, Happening[]>();
    for (const x of items) { const k = x.start.slice(0, 7); m.set(k, [...(m.get(k) ?? []), x]); }
    return [...m.entries()];
  }, [items]);
  return (
    <Block id="happenings" title={t.happTitle} lead={t.happLead} explain="happenings" sources={sources}
      actions={<SegmentedControl size="sm" label={t.happTitle} value={f} onChange={setF}
        options={[{ value: "all", label: t.filterAll }, { value: "city", label: t.filterCity }, { value: "home", label: t.filterHome }]} />}>
      {extra >= 500 && !all && (
        <p className="mb-4 rounded-md border-l-4 border-lantern bg-lantern/10 px-4 py-3 text-sm">{t.extraTotal(fmt.approx(extra, lang))}</p>
      )}
      {items.length === 0 && <p className="text-sm text-muted">{t.eventsNone}</p>}
      <div className="flex flex-col gap-6">
        {byMonth.map(([month, list]) => (
          <div key={month}>
            <p className="mb-2 text-sm font-semibold text-muted">{t.monthsFull[Number(month.slice(5)) - 1].replace(/^./, (c) => c.toUpperCase())} {month.slice(0, 4)}</p>
            <ul className="divide-y divide-line rounded-lg border border-line">
              {list.map((e) => <EventRow key={e.id} e={e} />)}
            </ul>
          </div>
        ))}
      </div>
      <button onClick={() => setAll(!all)} className="mt-4 text-sm font-medium text-accent-ink hover:underline">
        {all ? t.less : t.showAll120}
      </button>
    </Block>
  );
}

function EventRow({ e }: { e: Happening }) {
  const { t, lang } = usePrefs();
  const a = new Date(e.start + "T00:00:00Z"), b = new Date(e.end + "T00:00:00Z");
  const inf = e.inflow;
  return (
    <li className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-3 p-4 sm:grid-cols-[4rem_minmax(0,1fr)_11rem] sm:gap-5">
      <div className="text-center">
        <div className="text-2xl font-bold leading-none num">{a.getUTCDate()}</div>
        <div className="mt-1 text-xs text-muted">{t.months[a.getUTCMonth()]}</div>
        {e.days > 1 && <div className="mt-1 text-[11px] text-muted">{t.days(e.days)}</div>}
      </div>
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold leading-snug">
          {e.market && <span aria-hidden>{FLAG[e.market]}</span>}
          <span className="text-pretty">{tr(e.name, lang)}</span>
        </p>
        <p className="mt-1 text-sm text-muted text-pretty">{tr(e.about, lang)}</p>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
          <span className={cx("inline-flex items-center gap-1 rounded-pill px-2 py-0.5 font-medium",
            e.in_forecast ? "bg-sunken text-muted" : "bg-lantern/15 text-warning")}>
            {e.in_forecast ? t.inForecast : t.onTop}<Hint text={e.in_forecast ? t.inForecastHint : t.onTopHint} />
          </span>
          <span className={cx("rounded-pill border px-2 py-0.5", e.confidence === "confirmed" ? "border-positive/40 text-positive" : "border-dashed border-line text-muted")}>
            {t.conf[e.confidence]}
          </span>
          {e.market && <Link href={`/market/${e.market}/`} className="text-accent-ink hover:underline">{t.homeHoliday}</Link>}
          {e.url && <a href={e.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent-ink hover:underline">{t.sourceLink}<ExternalLink size={11} aria-hidden /></a>}
        </div>
        {e.days > 1 && <p className="mt-1 text-xs text-muted sm:hidden">{tr(e.when, lang)}</p>}
      </div>
      <div className="col-span-2 flex items-end justify-between gap-4 border-t border-line pt-3 sm:col-span-1 sm:flex-col sm:items-end sm:justify-start sm:border-0 sm:pt-0">
        <div className="w-28 sm:w-full">
          <div className="flex items-center justify-between gap-1 text-xs text-muted">
            <span className="inline-flex items-center gap-1">{t.significance}<Hint text={t.hint.significance} align="end" /></span>
            <span className="font-semibold text-ink num">{e.significance}</span>
          </div>
          <div className="mt-1 h-1.5 rounded-pill bg-sunken" aria-hidden><div className={cx("h-1.5 rounded-pill", LEVEL_TONE[e.level])} style={{ width: `${e.significance}%` }} /></div>
          <div className="mt-1 text-xs text-muted">{t.level[e.level]}</div>
        </div>
        {inf && Math.abs(inf.extra) >= 100 && (
          <div className="text-right">
            <div className={cx("inline-flex items-center gap-1 text-base font-bold num", inf.extra < 0 ? "text-negative" : e.in_forecast ? "text-muted" : "text-ink")}>
              {inf.extra < 0 ? t.lessPeople(fmt.approx(-inf.extra, lang)) : t.extraPeople(fmt.approx(inf.extra, lang))}
              <Hint text={<>{t.hint.inflow}<br /><span className="text-muted">{fmt.approx(inf.lo, lang)} – {fmt.approx(inf.hi, lang)}, {fmt.approx(inf.per_day, lang)} {t.perDay}</span></>} align="end" />
            </div>
            <div className="text-xs text-muted">{fmt.approx(Math.abs(inf.per_day), lang)} {t.perDay}</div>
          </div>
        )}
      </div>
    </li>
  );
}
