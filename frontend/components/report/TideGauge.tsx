"use client";
import { fmt, pick } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Horizon } from "@/lib/types";

/**
 * «Футшток» — a tide staff. The signature element of the product: where this horizon's forecast sits
 * against the 3-year normal (0) and last year. The 80% interval is the shaded segment; the pointer is the
 * point forecast. Range ±40%, clamped. Marker moves 220 ms on horizon change (off under reduced motion).
 */
export function TideGauge({ h, height = 176 }: { h: Horizon; height?: number }) {
  const { lang, t } = usePrefs();
  if (!h.normal) return null;
  const R = 40;
  const pos = (v: number) => {
    const pct = Math.max(-R, Math.min(R, (v / h.normal! - 1) * 100));
    return height / 2 - (pct / R) * (height / 2 - 6);
  };
  const yP = pos(h.point), yLo = pos(h.lo80), yHi = pos(h.hi80);
  const yLY = h.last_year ? pos(h.last_year) : null;
  const ticks = [-40, -20, 0, 20, 40];
  const label = `${pick(lang, "Прогноз", "Forecast", "Dự báo")} ${fmt.pct(h.vs_normal_pct, lang)} ${t.vsNormal}`;
  return (
    <svg width="64" height={height} viewBox={`0 0 64 ${height}`} role="img" aria-label={label} className="shrink-0 overflow-visible">
      <rect x="18" y="0" width="10" height={height} rx="5" fill="rgb(var(--sunken))" />
      {ticks.map((p) => {
        const y = height / 2 - (p / R) * (height / 2 - 6);
        return (
          <g key={p}>
            <line x1={p === 0 ? 10 : 14} x2="18" y1={y} y2={y} stroke="rgb(var(--muted))" strokeWidth={p === 0 ? 1.5 : 1} />
            <text x="8" y={y + 3.5} textAnchor="end" fontSize="10" fill="rgb(var(--muted))" className="num">{p === 0 ? pick(lang, "норма", "norm", "chuẩn") : `${p > 0 ? "+" : "−"}${Math.abs(p)}`}</text>
          </g>
        );
      })}
      <rect x="18" width="10" rx="5" fill="rgb(var(--s1))" fillOpacity=".35" style={{ transition: "all var(--dur-base) var(--ease-tide)" }}
        y={Math.min(yLo, yHi)} height={Math.max(4, Math.abs(yLo - yHi))} />
      {yLY != null && <line x1="16" x2="30" y1={yLY} y2={yLY} stroke="rgb(var(--ink))" strokeWidth="1.5" strokeDasharray="2 2" style={{ transition: "all var(--dur-base) var(--ease-tide)" }} />}
      <g style={{ transform: `translateY(${yP}px)`, transition: "transform var(--dur-slow) var(--ease-tide)" }}>
        <path d="M30 0 l9 -6 v12 z" fill="rgb(var(--lantern))" />
        <line x1="16" x2="30" y1="0" y2="0" stroke="rgb(var(--lantern))" strokeWidth="2.5" />
      </g>
      {yLY != null && <text x="34" y={yLY + 3.5} fontSize="10" fill="rgb(var(--muted))" opacity={Math.abs(yLY - yP) < 12 ? 0 : 1}>{pick(lang, "год назад", "last yr", "năm trước")}</text>}
    </svg>
  );
}
