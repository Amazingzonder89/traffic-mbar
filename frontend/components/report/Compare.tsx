"use client";
import { AlertTriangle, Plus, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt, pick, tr } from "@/lib/i18n";
import { useReducedMotion } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { CityIndexRow, Report } from "@/lib/types";
import { ChartFrame } from "../charts/ChartFrame";
import { Crumbs } from "../ui/chrome";
import { Card, EmptyState, SegmentedControl, Skeleton, Trend, cx } from "../ui/primitives";

const SLOTS = ["s1", "s2", "s3"] as const;
const DATA_BASE = process.env.NEXT_PUBLIC_DATA_BASE ?? "/data";

export function Compare({ cities }: { cities: CityIndexRow[] }) {
  const { t, lang } = usePrefs();
  const router = useRouter();
  const sp = useSearchParams();
  const reduced = useReducedMotion();
  const initial = (sp.get("cities") ?? "SGN,DAD,CXR").split(",").map((s) => s.toUpperCase()).filter((s) => cities.some((c) => c.iata === s)).slice(0, 3);
  // colour follows the city: a slot is assigned on add and kept until removed
  const [sel, setSel] = useState<{ iata: string; slot: (typeof SLOTS)[number] }[]>(initial.map((iata, i) => ({ iata, slot: SLOTS[i] })));
  const [data, setData] = useState<Record<string, Report | "error">>({});
  const [mode, setMode] = useState<"index" | "abs">("index");
  const [cursor, setCursor] = useState<number | null>(null);
  useEffect(() => {
    router.replace(`/compare/?cities=${sel.map((s) => s.iata).join(",")}`, { scroll: false });
    sel.forEach(({ iata }) => {
      if (data[iata]) return;
      fetch(`${DATA_BASE}/${iata}.json`).then((r) => (r.ok ? r.json() : Promise.reject())).then((j) => setData((d) => ({ ...d, [iata]: j })))
        .catch(() => setData((d) => ({ ...d, [iata]: "error" })));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sel]);
  const ready = sel.filter((s) => data[s.iata] && data[s.iata] !== "error").map((s) => ({ ...s, r: data[s.iata] as Report }));
  const rows = useMemo(() => {
    if (!ready.length) return [];
    const base: Record<string, number> = {};
    ready.forEach(({ iata, r }) => {
      const y19 = r.history!.monthly.filter((m) => m.period.startsWith("2019"));
      base[iata] = y19.reduce((a, m) => a + m.total, 0) / Math.max(y19.length, 1);
    });
    const periods = ready[0].r.history!.monthly.map((m) => m.period).filter((p) => p >= "2023-01");
    return periods.map((p) => {
      const row: Record<string, number | string | null> = { period: p };
      ready.forEach(({ iata, r }) => {
        const m = r.history!.monthly.find((x) => x.period === p);
        row[iata] = m ? (mode === "index" ? Math.round((m.total / base[iata]) * 1000) / 10 : m.total) : null;
      });
      return row;
    });
  }, [ready, mode]);
  const free = SLOTS.find((s) => !sel.some((x) => x.slot === s));
  const add = (iata: string) => free && setSel([...sel, { iata, slot: free }]);
  const remove = (iata: string) => sel.length > 2 && setSel(sel.filter((s) => s.iata !== iata));
  const cur = cursor != null ? rows[cursor] : rows[rows.length - 1];
  const v = (x: number | string | null | undefined) => (typeof x === "number" ? (mode === "index" ? fmt.dec(x, lang, 1) : fmt.compact(x, lang)) : "—");
  const lastIdx = rows.length - 1;
  // direct labels at line ends, nudged apart so they never overlap (≥14 px)
  const endY = useMemo(() => {
    const last = rows[lastIdx];
    if (!last) return {} as Record<string, number>;
    const vals = ready.map(({ iata }) => ({ iata, v: Number(last[iata] ?? 0) })).sort((a, b) => b.v - a.v);
    return Object.fromEntries(vals.map((x, i) => [x.iata, i]));
  }, [rows, ready, lastIdx]);
  const placed: Record<string, number> = {};

  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={[{ label: t.compareTitle }]} /></div>
      <h1 className="mt-6 text-3xl font-semibold">{t.compareTitle}</h1>
      <p className="measure mt-2 text-muted text-pretty">{t.compareLead}</p>

      <div className="mt-6 flex flex-wrap items-center gap-2">
        {sel.map((s) => {
          const c = cities.find((x) => x.iata === s.iata)!;
          return (
            <span key={s.iata} className="inline-flex h-9 items-center gap-2 rounded-pill border border-line bg-surface pl-3 pr-1 text-sm">
              <span className={cx("h-2.5 w-2.5 rounded-pill", `bg-${s.slot}`)} aria-hidden />{c.name[lang]}
              <button onClick={() => remove(s.iata)} disabled={sel.length <= 2} aria-label={`${t.remove}: ${c.name[lang]}`}
                className="inline-flex h-7 w-7 items-center justify-center rounded-pill text-muted hover:bg-sunken hover:text-ink disabled:opacity-30"><X size={14} /></button>
            </span>
          );
        })}
        {free && (
          <label className="inline-flex h-9 items-center gap-1 rounded-pill border border-dashed border-line pl-3 pr-2 text-sm text-muted">
            <Plus size={14} aria-hidden /><span className="sr-only">{t.addCity}</span>
            <select className="bg-transparent text-ink focus:outline-none" value="" onChange={(e) => e.target.value && add(e.target.value)}>
              <option value="">{t.addCity}</option>
              {cities.filter((c) => !sel.some((s) => s.iata === c.iata)).map((c) => <option key={c.iata} value={c.iata}>{c.name[lang]}</option>)}
            </select>
          </label>
        )}
      </div>

      <p className="mt-4 flex items-start gap-2 text-sm text-warning"><AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />{t.compareWarn}</p>

      <div className="mt-6">
        <ChartFrame title={t.historyTitle} unit={mode === "index" ? t.indexNote : pick(lang, "прибытий в месяц", "arrivals per month", "lượt khách mỗi tháng")} height={360}
          loading={ready.length < sel.length && !Object.values(data).includes("error")}
          empty={sel.some((s) => data[s.iata] === "error") ? { title: t.errorTitle, body: t.errorBody } : null}
          actions={<SegmentedControl size="sm" label={t.metric} value={mode} onChange={setMode} options={[{ value: "index", label: t.indexed }, { value: "abs", label: t.absolute }]} />}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 12, right: 96, bottom: 0, left: 0 }}
              onMouseMove={(s) => setCursor(typeof s?.activeTooltipIndex === "number" ? s.activeTooltipIndex : null)} onMouseLeave={() => setCursor(null)}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="period" tickFormatter={(p: string) => { const [y, m] = p.split("-"); return `${t.months[+m - 1]} ${y.slice(2)}`; }} tickLine={false} axisLine={false} minTickGap={28} />
              <YAxis tickFormatter={(x) => (mode === "index" ? String(x) : fmt.compact(x, lang))} tickLine={false} axisLine={false} width={68} />
              <Tooltip content={() => null} cursor={{ stroke: "rgb(var(--muted))" }} />
              {ready.map(({ iata, slot }) => (
                <Line key={iata} dataKey={iata} stroke={`rgb(var(--${slot}))`} strokeWidth={2} dot={false} isAnimationActive={!reduced}
                  activeDot={{ r: 4, stroke: "rgb(var(--surface))", strokeWidth: 2 }}
                  label={(p: { index: number; x: number; y: number }) => {
                    if (p.index !== lastIdx) return <g key={`${iata}-${p.index}`} />;
                    let y = p.y + 4;
                    const rank = endY[iata] ?? 0;
                    const above = Object.entries(placed).filter(([k]) => (endY[k] ?? 0) < rank).map(([, v]) => v);
                    for (const a of above) if (y - a < 14) y = a + 14;
                    placed[iata] = y;
                    return (
                    <text key={iata} x={p.x + 8} y={y} fontSize={12} fontWeight={600} fill="rgb(var(--ink))">{tr(cities.find((c) => c.iata === iata)?.name, lang)}</text>); }} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </ChartFrame>
      </div>

      {/* synced with the chart cursor */}
      <Card className="mt-6 overflow-x-auto p-4 sm:p-6">
        {ready.length < 2 ? <Skeleton className="h-40 w-full" /> : (
          <table className="w-full min-w-[560px] text-sm num">
            <thead>
              <tr className="text-left text-muted">
                <th scope="col" className="py-2 pr-4 font-medium">{t.metric}</th>
                {ready.map(({ iata, slot, r }) => <th key={iata} scope="col" className="py-2 pr-4 font-medium text-ink"><span className="inline-flex items-center gap-2"><span className={cx("h-2.5 w-2.5 rounded-pill", `bg-${slot}`)} aria-hidden />{tr(r.city.name, lang)}</span></th>)}
              </tr>
            </thead>
            <tbody className="[&_td]:py-2 [&_td]:pr-4 [&_th]:py-2 [&_th]:pr-4 [&_th]:text-left [&_th]:font-normal [&_th]:text-muted [&_tr]:border-t [&_tr]:border-line">
              <tr className="bg-sunken/40"><th scope="row">{cur?.period ?? ""} — {t.atCursor}</th>{ready.map(({ iata }) => <td key={iata} className="font-medium">{v(cur?.[iata])}</td>)}</tr>
              <tr><th scope="row">{t.forecast30}</th>{ready.map(({ iata, r }) => <td key={iata}>{r.horizons ? fmt.compact(r.horizons["30"].point, lang) : <span className="text-muted">{t.noForecast}</span>}</td>)}</tr>
              <tr><th scope="row">{t.vsLastYear}</th>{ready.map(({ iata, r }) => <td key={iata}>{r.horizons ? <Trend value={r.horizons["30"].yoy_pct}>{fmt.pct(r.horizons["30"].yoy_pct, lang, 1)}</Trend> : "—"}</td>)}</tr>
              <tr><th scope="row">{t.vsNormal}</th>{ready.map(({ iata, r }) => <td key={iata}>{r.horizons ? <Trend value={r.horizons["30"].vs_normal_pct}>{fmt.pct(r.horizons["30"].vs_normal_pct, lang, 1)}</Trend> : "—"}</td>)}</tr>
              <tr><th scope="row">{t.kpiYoy}</th>{ready.map(({ iata, r }) => <td key={iata}>{fmt.pct(r.kpis?.yoy_30d_pct, lang, 1)}</td>)}</tr>
              <tr><th scope="row">{t.kpiAirport}</th>{ready.map(({ iata, r }) => <td key={iata}>{r.kpis?.airport_7d_yoy_pct == null ? "—" : fmt.pct(r.kpis.airport_7d_yoy_pct, lang, 1)}</td>)}</tr>
              <tr><th scope="row">{t.cagr}{ready[0].r.history?.cagr ? ` ${ready[0].r.history.cagr.from}–${ready[0].r.history.cagr.to}` : ""}</th>{ready.map(({ iata, r }) => <td key={iata}>{fmt.pct(r.history?.cagr?.pct, lang, 1)}</td>)}</tr>
              <tr><th scope="row">{t.kpiSeason}</th>{ready.map(({ iata, r }) => <td key={iata}>{fmt.dec(r.kpis?.seasonal_index, lang)}</td>)}</tr>
            </tbody>
          </table>
        )}
      </Card>
      {sel.length < 2 && <EmptyState title={t.compareLead} />}
    </div>
  );
}
