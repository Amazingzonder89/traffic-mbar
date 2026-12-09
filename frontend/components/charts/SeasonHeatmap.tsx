"use client";
import { useState } from "react";
import { fmt, pick } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { cx } from "../ui/primitives";

/** Month × year heatmap. Sequential single hue (s1) light→dark by volume; COVID years read as near-empty, which is the point. */
export function SeasonHeatmap({ season }: { season: NonNullable<Report["seasonality"]> }) {
  const { t, lang } = usePrefs();
  const [hover, setHover] = useState<{ y: number; m: number } | null>(null);
  const max = Math.max(...season.grid.flatMap((r) => r.months.map((c) => c?.v ?? 0)));
  const cell = hover ? season.grid.find((r) => r.year === hover.y)?.months[hover.m] : null;
  const steps = [0.08, 0.2, 0.35, 0.5, 0.68, 0.85, 1];
  const allEst = season.grid.every((r) => r.months.every((c) => !c || c.est));
  const alpha = (v: number) => steps[Math.min(steps.length - 1, Math.floor((v / max) * steps.length))];
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-separate text-xs num" style={{ borderSpacing: 2 }} onMouseLeave={() => setHover(null)}>
          <thead>
            <tr><th className="w-12" />{t.months.map((m) => <th key={m} scope="col" className="pb-1 font-normal text-muted">{m}</th>)}</tr>
          </thead>
          <tbody>
            {season.grid.map((r) => (
              <tr key={r.year}>
                <th scope="row" className="pr-2 text-left font-normal text-muted">{r.year}</th>
                {r.months.map((c, m) => {
                  const a = c ? alpha(c.v) : 0;
                  const on = hover?.y === r.year && hover?.m === m;
                  return (
                    <td key={m} onMouseEnter={() => c && setHover({ y: r.year, m })}
                      aria-label={c ? `${t.monthsFull[m]} ${r.year}: ${fmt.int(c.v, lang)}` : undefined}
                      className={cx("h-8 rounded-sm text-center align-middle transition-shadow duration-fast",
                        !c && "bg-sunken/50", c?.est && !allEst && "outline-dashed outline-1 -outline-offset-2 outline-muted/70",
                        on && "ring-2 ring-ink")}
                      style={c ? { background: `rgb(var(--s1) / ${a})`, color: a > 0.6 ? "rgb(var(--on-accent))" : "rgb(var(--ink))" } : undefined}>
                      {c && <span className="hidden lg:inline">{fmt.int(c.v / 1000, lang)}</span>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex min-h-[2.5rem] flex-wrap items-center justify-between gap-3 text-xs text-muted" aria-live="polite">
        <span>
          {cell && hover ? (
            <><span className="font-medium text-ink">{t.monthsFull[hover.m]} {hover.y}</span>: {fmt.int(cell.v, lang)} · {fmt.pct(cell.dev, lang)} {pick(lang, "к норме месяца", "vs month normal", "so với mức thường lệ của tháng")}{cell.est && ` · ${t.estimate}`}</>
          ) : <>{t.seasonNote} {pick(lang, "Числа в ячейках — тыс. прибытий.", "Cell values in thousands.", "Số trong ô tính bằng nghìn lượt khách.")}{allEst && ` ${pick(lang, "Все значения — оценка по провинции.", "All values are provincial estimates.", "Tất cả giá trị đều là ước tính theo tỉnh.")}`}</>}
        </span>
        <span className="inline-flex items-center gap-1" aria-hidden>
          {pick(lang, "меньше", "less", "ít hơn")}
          {steps.map((s) => <span key={s} className="h-3 w-4 rounded-sm" style={{ background: `rgb(var(--s1) / ${s})` }} />)}
          {pick(lang, "больше", "more", "nhiều hơn")}
        </span>
      </div>
    </div>
  );
}
