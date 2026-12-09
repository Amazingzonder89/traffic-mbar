"use client";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt, pick } from "@/lib/i18n";
import { useReducedMotion } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { Horizon } from "@/lib/types";

type Row = Horizon["chart"]["points"][number] & { band80?: [number, number] | null; band95?: [number, number] | null; fc?: number | null };

/** History = solid line with a soft fill; forecast = dashed line inside an 80% (and 95% for 90 days) envelope; «сегодня» rule. */
export function ForecastChart({ h, horizon, showLastYear, highlightDate }: { h: Horizon; horizon: 7 | 30 | 90; showLastYear: boolean; highlightDate?: string | null }) {
  const { t, lang } = usePrefs();
  const reduced = useReducedMotion();
  const pts = h.chart.points;
  const lastActual = [...pts].reverse().find((p) => p.actual != null);
  const data: Row[] = pts.map((p) => ({
    ...p,
    band80: p.lo80 != null && p.hi80 != null ? [p.lo80, p.hi80] : null,
    band95: horizon === 90 && p.lo95 != null && p.hi95 != null ? [p.lo95, p.hi95] : null,
    // forecast line starts at the last actual value so the two read as one story
    fc: p.forecast ?? (p === lastActual ? p.actual : null),
  }));
  const week = h.chart.granularity === "week";
  const tickFmt = (d: string) => fmt.date(d, lang, week ? { month: "short", year: "2-digit" } : { day: "numeric", month: "short" });
  // snap highlight (news date) to the nearest chart point
  let hl: Row | undefined;
  if (highlightDate) {
    const target = new Date(highlightDate).getTime();
    hl = data.reduce<Row | undefined>((best, p) => {
      const d = Math.abs(new Date(p.t).getTime() - target);
      return !best || d < Math.abs(new Date(best.t).getTime() - target) ? p : best;
    }, undefined);
    if (hl && Math.abs(new Date(hl.t).getTime() - target) > (week ? 8 : 1.5) * 864e5) hl = undefined;
  }
  const y = (p?: Row) => p?.actual ?? p?.forecast ?? undefined;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={data} margin={{ top: 16, right: 8, bottom: 0, left: 0 }}>
        <defs>
          <linearGradient id="histFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgb(var(--s1))" stopOpacity={0.18} />
            <stop offset="100%" stopColor="rgb(var(--s1))" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} strokeDasharray="0" />
        <XAxis dataKey="t" tickFormatter={tickFmt} tickLine={false} axisLine={false} minTickGap={36} />
        <YAxis tickFormatter={(v) => fmt.compact(v, lang)} tickLine={false} axisLine={false} width={68} domain={[0, "auto"]} />
        {data.some((d) => d.band95) && <Area dataKey="band95" stroke="none" fill="rgb(var(--s1))" fillOpacity={0.08} isAnimationActive={!reduced} connectNulls={false} activeDot={false} />}
        <Area dataKey="band80" stroke="none" fill="rgb(var(--s1))" fillOpacity={0.18} isAnimationActive={!reduced} animationDuration={220} connectNulls={false} activeDot={false} />
        <Area dataKey="actual" stroke="rgb(var(--s1))" strokeWidth={2} fill="url(#histFill)" isAnimationActive={false} connectNulls dot={false}
          activeDot={{ r: 4, stroke: "rgb(var(--surface))", strokeWidth: 2 }} />
        {showLastYear && <Line dataKey="last_year" stroke="rgb(var(--muted))" strokeWidth={1.5} strokeDasharray="2 4" dot={false} isAnimationActive={false} activeDot={false} />}
        <Line dataKey="fc" stroke="rgb(var(--s1))" strokeWidth={2} strokeDasharray="6 4" dot={false} isAnimationActive={!reduced} animationDuration={220}
          activeDot={{ r: 4, stroke: "rgb(var(--surface))", strokeWidth: 2 }} connectNulls={false} />
        <ReferenceLine x={lastActual?.t} stroke="rgb(var(--ink))" strokeOpacity={0.5} strokeWidth={1}
          label={{ value: t.today, position: "insideTopRight", fill: "rgb(var(--muted))", fontSize: 12 }} />
        {hl && y(hl) != null && <ReferenceDot x={hl.t} y={y(hl)} r={6} fill="rgb(var(--lantern))" stroke="rgb(var(--surface))" strokeWidth={2} />}
        <Tooltip cursor={{ stroke: "rgb(var(--muted))", strokeWidth: 1 }} content={<Tip week={week} />} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

function Tip({ active, payload, week }: { active?: boolean; payload?: { payload: Row }[]; week: boolean }) {
  const { t, lang } = usePrefs();
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const isFc = p.forecast != null;
  return (
    <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
      <div className="mb-1 font-medium">{fmt.date(p.t, lang, { day: "numeric", month: "long", year: "numeric" })}{week && pick(lang, ", неделя", ", week", ", tuần")}</div>
      {isFc ? (
        <>
          <Row label={t.forecast} v={fmt.int(p.forecast, lang)} swatch="dash" />
          <div className="text-muted">{t.band80}: {fmt.int(p.lo80, lang)}–{fmt.int(p.hi80, lang)}</div>
          {p.partial && <div className="text-muted">{pick(lang, "неполная неделя", "partial week", "tuần chưa trọn")}</div>}
        </>
      ) : <Row label={t.actual} v={fmt.int(p.actual, lang)} swatch="solid" />}
      {p.last_year != null && <Row label={t.lastYear} v={fmt.int(p.last_year, lang)} swatch="dot" />}
      <div className="mt-1 text-muted">{t.source}: {isFc ? "Prophet" : pick(lang, "статистика × авиатрафик", "statistics × flights", "thống kê × chuyến bay")}</div>
    </div>
  );
}

function Row({ label, v, swatch }: { label: string; v: string; swatch: "solid" | "dash" | "dot" }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="inline-flex items-center gap-1.5">
        <svg width="16" height="6" aria-hidden><line x1="0" y1="3" x2="16" y2="3" stroke={swatch === "dot" ? "rgb(var(--muted))" : "rgb(var(--s1))"} strokeWidth="2"
          strokeDasharray={swatch === "dash" ? "5 3" : swatch === "dot" ? "2 3" : undefined} /></svg>{label}
      </span>
      <span className="font-medium">{v}</span>
    </div>
  );
}

export function ForecastLegend({ showLastYear, has95 }: { showLastYear: boolean; has95: boolean }) {
  const { t } = usePrefs();
  const item = (el: React.ReactNode, label: string) => <span className="inline-flex items-center gap-1.5">{el}{label}</span>;
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
      {item(<svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke="rgb(var(--s1))" strokeWidth="2" /></svg>, t.actual)}
      {item(<svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke="rgb(var(--s1))" strokeWidth="2" strokeDasharray="5 3" /></svg>, t.forecast)}
      {item(<span className="h-3 w-4 rounded-sm bg-s1/20" aria-hidden />, t.band80)}
      {has95 && item(<span className="h-3 w-4 rounded-sm bg-s1/10" aria-hidden />, t.band95)}
      {showLastYear && item(<svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke="rgb(var(--muted))" strokeWidth="1.5" strokeDasharray="2 3" /></svg>, t.lastYear)}
    </div>
  );
}
