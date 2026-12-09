"use client";
import { fmt, pick } from "@/lib/i18n";
import { COPY } from "@/lib/explain";
import { usePrefs } from "@/lib/prefs";
import type { Horizon } from "@/lib/types";
import { Trend, cx } from "../ui/primitives";

/**
 * Forecast bridge, honest version of a waterfall: totals are bars from zero on one scale (usual level, forecast with its
 * 80% band, last year); the two steps between them are shown as signed changes on their own scale, so a −2% step is still
 * visible without truncating the axis of the totals.
 */
export function Bridge({ h }: { h: Horizon }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const normal = h.normal;
  const base = h.baseline_point ?? h.point;
  const max = Math.max(h.hi80, normal ?? 0, h.last_year ?? 0) * 1.04;
  const w = (v: number) => `${(v / max) * 100}%`;
  const steps = normal ? [
    { key: "model", label: c.bridgeModel, abs: base - normal, pct: ((base - normal) / normal) * 100 },
    { key: "sig", label: c.bridgeSignals, abs: h.point - base, pct: ((h.point - base) / base) * 100 },
  ] : [{ key: "sig", label: c.bridgeSignals, abs: h.point - base, pct: ((h.point - base) / base) * 100 }];
  const smax = Math.max(...steps.map((s) => Math.abs(s.pct)), 5);

  const Total = ({ label, v, tone, band, dashed }: { label: string; v: number; tone: string; band?: [number, number]; dashed?: boolean }) => (
    <li className="grid grid-cols-[minmax(7rem,9rem)_1fr_auto] items-center gap-3 sm:grid-cols-[9.5rem_1fr_5rem]">
      <span className="text-sm">{label}</span>
      <span className="relative h-6" aria-hidden>
        <span className="absolute inset-y-0 left-0 rounded-r-sm" style={{ width: w(v) }}>
          <span className={cx("block h-full rounded-r-sm", tone, dashed && "border border-dashed border-muted/70 bg-transparent")} />
        </span>
        {band && <>
          <span className="absolute top-1/2 h-px -translate-y-1/2 bg-ink/70" style={{ left: w(band[0]), width: `calc(${w(band[1])} - ${w(band[0])})` }} />
          <span className="absolute top-1 bottom-1 w-px bg-ink/70" style={{ left: w(band[0]) }} />
          <span className="absolute top-1 bottom-1 w-px bg-ink/70" style={{ left: w(band[1]) }} />
        </>}
        {h.last_year != null && <span className="absolute -top-1 -bottom-1 w-0 border-l border-dashed border-ink/50" style={{ left: w(h.last_year) }} />}
      </span>
      <span className="text-right font-medium num">{fmt.compact(v, lang)}</span>
    </li>
  );

  return (
    <div>
      <ol className="flex flex-col gap-3">
        {normal != null && <Total label={c.bridgeNormal} v={normal} tone="bg-s1/35" />}
        {steps.map((s) => (
          <li key={s.key} className="grid grid-cols-[minmax(7rem,9rem)_1fr_auto] items-center gap-3 sm:grid-cols-[9.5rem_1fr_5rem]">
            <span className="pl-3 text-sm text-muted">{s.abs >= 0 ? "+" : "−"} {s.label}</span>
            <span className="relative h-3" aria-hidden>
              <span className="absolute inset-y-0 left-1/2 w-px bg-line" />
              <span className={cx("absolute inset-y-0 rounded-sm", s.pct >= 0 ? "bg-positive/80" : "bg-negative/80")}
                style={s.pct >= 0 ? { left: "50%", width: `${(Math.abs(s.pct) / smax) * 50}%` } : { right: "50%", width: `${(Math.abs(s.pct) / smax) * 50}%` }} />
            </span>
            <span className="text-right text-sm num"><Trend value={s.pct} size={13}>{fmt.pct(s.pct, lang, 1)}</Trend></span>
          </li>
        ))}
        <Total label={`= ${c.bridgeResult}`} v={h.point} tone="bg-s1" band={[h.lo80, h.hi80]} />
        {h.last_year != null && <Total label={c.bridgeLY[0].toUpperCase() + c.bridgeLY.slice(1)} v={h.last_year} tone="" dashed />}
      </ol>
      {h.yoy_pct != null && <p className="mt-5 border-t border-line pt-4 text-sm">
        {pick(lang, "Итог к тем же датам прошлого года", "Net vs the same dates last year", "Tổng so với cùng các ngày năm trước")}: <Trend value={h.yoy_pct}><b className="num">{fmt.pct(h.yoy_pct, lang, 1)}</b></Trend>
        {h.vs_normal_pct != null && <span className="text-muted"> · {pick(lang, "к обычному уровню", "vs usual level", "so với mức thường lệ")} <span className="num">{fmt.pct(h.vs_normal_pct, lang, 1)}</span></span>}
      </p>}
      <div className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-s1" aria-hidden />{c.bridgeResult}</span>
        <span className="inline-flex items-center gap-1.5"><span className="relative h-3 w-5" aria-hidden><span className="absolute top-1/2 h-px w-full bg-ink/70" /><span className="absolute inset-y-0 left-0 w-px bg-ink/70" /><span className="absolute inset-y-0 right-0 w-px bg-ink/70" /></span>80%</span>
        {h.last_year != null && <span className="inline-flex items-center gap-1.5"><span className="h-3 w-0 border-l border-dashed border-ink/60" aria-hidden />{c.bridgeLY}</span>}
      </div>
    </div>
  );
}
