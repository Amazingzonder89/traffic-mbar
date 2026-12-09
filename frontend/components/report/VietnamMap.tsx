"use client";
import Link from "next/link";
import { useState } from "react";
import { fmt, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { CityIndexRow } from "@/lib/types";
import { CONTEXT_PATH, MAP_H, MAP_W, VN_PATH, project } from "@/lib/vietnam-map";

/**
 * Landing map. Dot area = 12-month volume; colour = flow vs the 3-year normal for the next 30 days
 * (diverging: lantern amber below → neutral → teal above). Hollow dashed dot = statistics only, no forecast.
 */
const LABEL_SIDE: Record<string, "l" | "r" | "b"> = { HAN: "l", HPH: "b", VDO: "r", HUI: "l", DAD: "r", UIH: "r", CXR: "r", DLI: "l", SGN: "l", PQC: "r" };

export function heatColor(p: number | null) {
  if (p == null) return "rgb(var(--faint))";
  const k = Math.max(-1, Math.min(1, p / 25));
  return k >= 0 ? `color-mix(in oklab, rgb(var(--s1)) ${Math.round(35 + 65 * k)}%, rgb(var(--muted)))`
    : `color-mix(in oklab, rgb(var(--lantern)) ${Math.round(35 + 65 * -k)}%, rgb(var(--muted)))`;
}

export function VietnamMap({ cities }: { cities: CityIndexRow[] }) {
  const { t, lang } = usePrefs();
  const [hover, setHover] = useState<string | null>(null);
  const maxV = Math.max(...cities.map((c) => c.last_12m ?? 0), 1);
  const hc = cities.find((c) => c.iata === hover);
  return (
    <figure className="relative">
      <svg viewBox={`-10 0 ${MAP_W + 80} ${MAP_H}`} className="h-auto w-full max-h-[640px]" role="group" aria-label={t.mapTitle}>
        <path d={CONTEXT_PATH} fill="rgb(var(--sunken))" opacity=".55" />
        <path d={VN_PATH} fill="rgb(var(--surface))" stroke="rgb(var(--line))" strokeWidth="1" strokeLinejoin="round" />
        {cities.map((c) => {
          const [x, y] = project(c.lon, c.lat);
          const r = 4 + 18 * Math.sqrt((c.last_12m ?? 0) / maxV);
          const full = c.tier === "full";
          const side = LABEL_SIDE[c.iata] ?? "r";
          const on = hover === c.iata;
          return (
            <Link key={c.iata} href={`/${c.iata}/`} aria-label={`${c.name[lang]}: ${full ? `${fmt.pct(c.heat_pct, lang)} ${t.vsNormal}` : t.noForecast}`}
              onMouseEnter={() => setHover(c.iata)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(c.iata)} onBlur={() => setHover(null)}
              className="outline-none [&:focus-visible>circle:last-of-type]:stroke-ink">
              {full && <circle cx={x} cy={y} r={r + 7} fill={heatColor(c.heat_pct)} opacity={on ? 0.28 : 0.16} />}
              <circle cx={x} cy={y} r={r} fill={full ? heatColor(c.heat_pct) : "rgb(var(--surface))"}
                stroke={full ? "rgb(var(--surface))" : "rgb(var(--muted))"} strokeWidth={full ? 2 : 1.5} strokeDasharray={full ? undefined : "3 2"}
                style={{ transition: "r var(--dur-base) var(--ease-tide)" }} />
              <text x={side === "r" ? x + r + 6 : side === "l" ? x - r - 6 : x} y={side === "b" ? y + r + 15 : y + 4} textAnchor={side === "r" ? "start" : side === "l" ? "end" : "middle"} fontSize="13"
                fontWeight={on ? 600 : 500} fill="rgb(var(--ink))" style={{ paintOrder: "stroke", stroke: "rgb(var(--bg))", strokeWidth: 3 }}>{c.name[lang]}</text>
            </Link>
          );
        })}
      </svg>
      <figcaption className="mt-2 flex flex-col gap-2 text-xs text-muted">
        <span className="font-medium text-ink">{t.mapTitle}</span>
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded-pill" style={{ background: heatColor(-25) }} />{t.mapLegendDown}</span>
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded-pill" style={{ background: heatColor(0) }} />±0</span>
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded-pill" style={{ background: heatColor(25) }} />{t.mapLegendUp}</span>
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded-pill border border-dashed border-muted" />{t.mapLegendNoForecast}</span>
        </span>
      </figcaption>
      {hc && (
        <div className="pointer-events-none absolute right-0 top-0 rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num" aria-hidden>
          <div className="font-medium">{tr(hc.name, lang)}</div>
          {hc.tier === "full" ? <>
            <div>{t.forecast30}: {fmt.compact(hc.forecast_30d, lang)}</div>
            <div>{fmt.pct(hc.heat_pct, lang, 1)} {t.vsNormal}</div>
          </> : <div>{t.noForecast}</div>}
        </div>
      )}
    </figure>
  );
}
