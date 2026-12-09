"use client";
import { Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { fmt, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Happening, Horizon } from "@/lib/types";
import { Hint } from "../ui/Hint";
import { cx } from "../ui/primitives";

type Day = { iso: string; date: Date; v: number | null; level: 0 | 1 | 2 | 3; events: Happening[] };

const iso = (d: Date) => d.toISOString().slice(0, 10);
const parse = (s: string) => new Date(s + "T00:00:00Z");

/** The memorable element: a month calendar where every day is coloured by the expected crowd, with event marks. */
export function CrowdCalendar({ h, events }: { h: Horizon; events: Happening[] }) {
  const { t, lang } = usePrefs();
  const days = useMemo<Day[]>(() => {
    const pts = h.chart.points.filter((p) => p.forecast != null);
    const weekly = h.chart.granularity === "week";
    const out: Day[] = [];
    for (let d = parse(h.start); d <= parse(h.end); d = new Date(d.getTime() + 864e5)) {
      const k = iso(d);
      const p = weekly ? [...pts].reverse().find((x) => x.t <= k) : pts.find((x) => x.t === k);
      out.push({ iso: k, date: d, v: p?.forecast ?? null, level: 1,
        events: events.filter((e) => e.start <= k && e.end >= k && (e.kind !== "market_holiday" || e.level !== "low")) });
    }
    const vals = out.map((x) => x.v).filter((v): v is number => v != null);
    const mean = vals.reduce((a, b) => a + b, 0) / Math.max(vals.length, 1);
    for (const x of out) {
      const r = x.v == null ? 0 : x.v / mean - 1;
      x.level = r < -0.1 ? 0 : r < 0.1 ? 1 : r < 0.25 ? 2 : 3;
    }
    return out;
  }, [h, events]);
  const peak = days.reduce((a, b) => ((b.v ?? 0) > (a.v ?? 0) ? b : a), days[0]);
  const [sel, setSel] = useState<string>(days.find((d) => d.events.length)?.iso ?? peak?.iso);
  const selected = days.find((d) => d.iso === sel) ?? days[0];
  const lvlName = [t.crowd.calm, t.crowd.usual, t.crowd.busy, t.crowd.peak];

  // rows: month label rows + weeks (Monday first)
  const rows: ({ month: string } | (Day | null)[])[] = [];
  let week: (Day | null)[] = [];
  let curMonth = -1;
  for (const d of days) {
    const m = d.date.getUTCMonth();
    if (m !== curMonth) {
      if (week.length) { while (week.length < 7) week.push(null); rows.push(week); week = []; }
      rows.push({ month: `${t.monthsFull[m].replace(/^./, (c) => c.toUpperCase())} ${d.date.getUTCFullYear()}` });
      curMonth = m;
      const wd = (d.date.getUTCDay() + 6) % 7;
      for (let i = 0; i < wd; i++) week.push(null);
    }
    week.push(d);
    if (week.length === 7) { rows.push(week); week = []; }
  }
  if (week.length) { while (week.length < 7) week.push(null); rows.push(week); }

  return (
    <section aria-labelledby="crowd-h" className="rounded-xl border border-line bg-surface p-5 sm:p-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-[60ch]">
          <h2 id="crowd-h" className="flex items-center gap-2 text-xl font-semibold">{t.crowdTitle}<Hint text={t.crowdHint} /></h2>
          <p className="mt-1 text-sm text-muted">{t.crowdLead}</p>
        </div>
        <ul className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted" aria-label="legend">
          {lvlName.map((n, i) => <li key={n} className="inline-flex items-center gap-1.5"><span className={cx("h-3 w-3 rounded-sm", `crowd-${i}`)} />{n}</li>)}
          <li className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-pill bg-lantern" />{t.eventMark}</li>
        </ul>
      </div>

      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div role="grid" aria-label={t.crowdTitle}>
          <div className="mb-1 grid grid-cols-7 gap-1 text-center text-[11px] text-muted" role="row">
            {t.weekdaysShort.map((w) => <span key={w} role="columnheader">{w}</span>)}
          </div>
          {rows.map((row, i) => "month" in row ? (
            <p key={i} className="mb-1 mt-3 text-sm font-semibold first:mt-0">{row.month}</p>
          ) : (
            <div key={i} role="row" className="mb-1 grid grid-cols-7 gap-1">
              {row.map((d, j) => d ? (
                <button key={d.iso} role="gridcell" onClick={() => setSel(d.iso)} aria-selected={sel === d.iso}
                  aria-label={`${fmt.date(d.iso, lang, { day: "numeric", month: "long" })}: ${lvlName[d.level]}${d.events.length ? `, ${d.events.map((e) => tr(e.name, lang)).join(", ")}` : ""}`}
                  className={cx("relative flex h-12 flex-col justify-between rounded-md p-1.5 text-left transition-transform sm:h-14",
                    `crowd-${d.level}`, sel === d.iso ? "ring-2 ring-ink ring-offset-2 ring-offset-surface" : "hover:-translate-y-px")}>
                  <span className="text-xs font-semibold leading-none num">{d.date.getUTCDate()}</span>
                  <span className="hidden text-[10px] leading-none opacity-80 num sm:block">{d.v != null ? fmt.compact(d.v, lang) : ""}</span>
                  {d.events.length > 0 && <span className="absolute right-1 top-1 h-2 w-2 rounded-pill bg-lantern ring-2 ring-white/70" aria-hidden />}
                </button>
              ) : <span key={j} />)}
            </div>
          ))}
        </div>

        {selected && (
          <aside aria-live="polite" className="rounded-lg bg-sunken/70 p-4 lg:sticky lg:top-24 lg:self-start">
            <p className="text-sm text-muted">{fmt.date(selected.iso, lang, { weekday: "long", day: "numeric", month: "long" })}</p>
            <p className="mt-1 text-3xl font-bold num">{selected.v != null ? fmt.compact(selected.v, lang) : "—"}</p>
            <p className="text-sm text-muted">{h.chart.unit === "per_day" ? t.chartPerDay : t.chartPerDayAvg}</p>
            <p className="mt-2 inline-flex items-center gap-2 text-sm font-medium"><span className={cx("h-3 w-3 rounded-sm", `crowd-${selected.level}`)} />{lvlName[selected.level]}</p>
            {selected.events.length > 0 && (
              <ul className="mt-4 flex flex-col gap-3 border-t border-line pt-3">
                {selected.events.map((e) => (
                  <li key={e.id} className="text-sm">
                    <p className="flex items-start gap-1.5 font-medium"><Sparkles size={14} className="mt-0.5 shrink-0 text-lantern" aria-hidden />{tr(e.name, lang)}</p>
                    <p className="mt-0.5 flex flex-wrap gap-x-2 pl-5 text-xs text-muted"><span>{tr(e.when, lang)}</span><span>{e.in_forecast ? t.inForecast : t.onTop}</span></p>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        )}
      </div>
    </section>
  );
}
