"use client";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt, pick, tr } from "@/lib/i18n";
import { useReducedMotion } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";

type F = NonNullable<Report["flights"]>;

export function FlightsDaily({ f }: { f: F }) {
  const { lang } = usePrefs();
  const reduced = useReducedMotion();
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={f.daily} margin={{ top: 8, right: 0, bottom: 0, left: 0 }} barCategoryGap={2}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="t" tickFormatter={(d) => fmt.date(d, lang)} tickLine={false} axisLine={false} minTickGap={40} />
        <YAxis tickLine={false} axisLine={false} width={36} />
        <Bar dataKey="flights" fill="rgb(var(--s1))" radius={[3, 3, 0, 0]} isAnimationActive={!reduced} />
        <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} content={({ active, payload }) => active && payload?.length ? (
          <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
            {fmt.date(payload[0].payload.t, lang, { weekday: "short", day: "numeric", month: "long" })}: <b>{payload[0].value}</b> {pick(lang, "рейсов", "flights", "chuyến bay")}
          </div>) : null} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Horizontal bars: values as text in ink, bar carries magnitude only. Domestic shown separately (it dwarfs the rest). */
export function FlightsByCountry({ f }: { f: F }) {
  const { lang, t } = usePrefs();
  const intl = f.by_country_30d.filter((c) => c.code !== "VN");
  const dom = f.by_country_30d.find((c) => c.code === "VN");
  const max = Math.max(...intl.map((c) => c.flights), 1);
  return (
    <div className="flex flex-col gap-4">
      {dom && <p className="text-sm text-muted">{tr(dom.name, lang)}: <span className="num text-ink">{fmt.int(dom.flights, lang)}</span> ({fmt.dec(dom.share, lang, 0)}%) · {t.intlShare} <span className="num text-ink">{fmt.dec(f.international_share_30d, lang, 0)}%</span></p>}
      <ul className="flex flex-col gap-2">
        {intl.map((c) => (
          <li key={c.code} className="grid grid-cols-[7.5rem_1fr_3.5rem] items-center gap-3 text-sm">
            <span className="truncate">{c.name[lang]}</span>
            <span className="h-3 rounded-r-sm bg-sunken" aria-hidden><span className="block h-3 rounded-r-sm bg-s1" style={{ width: `${(c.flights / max) * 100}%` }} /></span>
            <span className="text-right num text-muted">{fmt.int(c.flights, lang)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
