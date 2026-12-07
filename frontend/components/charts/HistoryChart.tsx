"use client";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt } from "@/lib/i18n";
import { useReducedMotion } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { MonthRow } from "@/lib/types";

/** Monthly arrivals, stacked international + domestic (2px surface gap between segments). */
export function HistoryChart({ rows, intlOnly }: { rows: MonthRow[]; intlOnly?: boolean }) {
  const { t, lang } = usePrefs();
  const reduced = useReducedMotion();
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} margin={{ top: 8, right: 0, bottom: 0, left: 0 }} barCategoryGap={1}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="period" tickFormatter={(p) => p.slice(0, 4)} tickLine={false} axisLine={false} interval={11} />
        <YAxis tickFormatter={(v) => fmt.compact(v, lang)} tickLine={false} axisLine={false} width={56} />
        <Bar dataKey="international" stackId="a" fill="rgb(var(--s1))" stroke="rgb(var(--surface))" strokeWidth={intlOnly ? 0 : 1} isAnimationActive={!reduced} />
        {!intlOnly && <Bar dataKey="domestic" stackId="a" fill="rgb(var(--s2))" stroke="rgb(var(--surface))" strokeWidth={1} radius={[2, 2, 0, 0]} isAnimationActive={!reduced} />}
        <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} content={({ active, payload }) => {
          if (!active || !payload?.length) return null;
          const r = payload[0].payload as MonthRow;
          const [y, m] = r.period.split("-").map(Number);
          return (
            <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
              <div className="mb-1 font-medium">{t.monthsFull[m - 1]} {y}{r.estimate && ` · ${t.estimate}`}</div>
              <div>{t.intl}: {fmt.int(r.international, lang)}</div>
              {!intlOnly && <div>{t.dom}: {fmt.int(r.domestic, lang)}</div>}
            </div>
          );
        }} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function HistoryLegend({ intlOnly }: { intlOnly?: boolean }) {
  const { t } = usePrefs();
  return (
    <div className="flex gap-4 text-xs text-muted">
      <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-s1" aria-hidden />{t.intl}</span>
      {!intlOnly && <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-s2" aria-hidden />{t.dom}</span>}
    </div>
  );
}
