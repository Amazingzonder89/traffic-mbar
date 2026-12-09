"use client";
import { Download } from "lucide-react";
import { useMemo, useState } from "react";
import { Bar, CartesianGrid, Cell, ComposedChart, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COPY } from "@/lib/explain";
import { fmt, pick, tr } from "@/lib/i18n";
import { useReducedMotion } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import type { MonthRow, Report } from "@/lib/types";
import { Block, Stat } from "../ui/Block";
import { DataTable } from "../charts/ChartFrame";
import { Badge, SegmentedControl, Trend, cx } from "../ui/primitives";

type Range = "12" | "36" | "60" | "all";
type Metric = "total" | "international" | "domestic";
type View = "month" | "year" | "overlay";

const HATCH = (
  <defs>
    <pattern id="hatch-s1" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="4" height="4" fill="rgb(var(--s1) / .6)" /><line x1="0" y1="0" x2="0" y2="4" stroke="rgb(var(--surface))" strokeWidth="1.3" />
    </pattern>
  </defs>
);

export function HistoryExplorer({ r }: { r: Report }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  const reduced = useReducedMotion();
  const all = r.history!.monthly;
  const intlOnly = r.kind === "country";
  const [range, setRange] = useState<Range>("36");
  const [metric, setMetric] = useState<Metric>(intlOnly ? "international" : "total");
  const [view, setView] = useState<View>("month");
  const [table, setTable] = useState(false);

  const val = (m: MonthRow) => (metric === "total" ? m.total : m[metric]);
  const rows = useMemo(() => (range === "all" ? all : all.slice(-Number(range))), [all, range]);
  const prev = useMemo(() => (range === "all" ? [] : all.slice(-2 * Number(range), -Number(range))), [all, range]);
  const avg12 = useMemo(() => rows.map((m) => {
    const i = all.indexOf(m);
    const win = all.slice(Math.max(0, i - 11), i + 1);
    return win.length === 12 ? win.reduce((s, x) => s + val(x), 0) / 12 : null;
  }), [rows, all, metric]); // eslint-disable-line react-hooks/exhaustive-deps

  const sum = rows.reduce((s, m) => s + val(m), 0);
  const prevSum = prev.length === rows.length ? prev.reduce((s, m) => s + val(m), 0) : null;
  const peak = rows.reduce((a, b) => (val(b) > val(a) ? b : a), rows[0]);
  const y2019 = all.filter((m) => m.period.startsWith("2019"));
  const last12 = all.slice(-12).reduce((s, m) => s + val(m), 0);
  const v2019 = y2019.length === 12 ? (last12 / y2019.reduce((s, m) => s + val(m), 0) - 1) * 100 : null;
  const demoN = rows.filter((m) => m.demo).length;
  const estN = rows.filter((m) => m.estimate).length;
  const monthName = (p: string) => { const [y, mo] = p.split("-").map(Number); return `${t.monthsFull[mo - 1]} ${y}`; };

  const years = useMemo(() => {
    const by = new Map<number, { year: number; total: number; months: number; demo: number }>();
    for (const m of rows) {
      const y = Number(m.period.slice(0, 4));
      const e = by.get(y) ?? { year: y, total: 0, months: 0, demo: 0 };
      e.total += val(m); e.months += 1; e.demo += m.demo ? 1 : 0;
      by.set(y, e);
    }
    const list = [...by.values()];
    return list.map((y, i) => ({ ...y, yoy: i > 0 && list[i - 1].months === 12 && y.months === 12 ? (y.total / list[i - 1].total - 1) * 100 : null }));
  }, [rows, metric]); // eslint-disable-line react-hooks/exhaustive-deps

  const overlay = useMemo(() => {
    const ys = [...new Set(rows.map((m) => Number(m.period.slice(0, 4))))];
    const data = Array.from({ length: 12 }, (_, i) => {
      const row: Record<string, number | string | null> = { m: t.months[i] };
      for (const y of ys) {
        const hit = all.find((x) => x.period === `${y}-${String(i + 1).padStart(2, "0")}`);
        row[y] = hit ? val(hit) : null;
      }
      return row;
    });
    return { ys, data };
  }, [rows, all, metric, t.months]); // eslint-disable-line react-hooks/exhaustive-deps
  const lastY = overlay.ys[overlay.ys.length - 1];
  const yearStyle = (y: number) => y === lastY ? { stroke: "rgb(var(--s1))", w: 2.5, dash: undefined, o: 1 }
    : y === lastY - 1 ? { stroke: "rgb(var(--s2))", w: 2, dash: undefined, o: 1 }
      : y === 2019 ? { stroke: "rgb(var(--ink))", w: 1.5, dash: "4 3", o: 0.7 }
        : { stroke: "rgb(var(--muted))", w: 1, dash: undefined, o: 0.35 };

  const csv = () => {
    const head = ["period", "international", "domestic", "total", "estimate", "demo"].join(",");
    const body = rows.map((m) => [m.period, m.international, m.domestic, m.total, m.estimate ? 1 : 0, m.demo ? 1 : 0].join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([head + "\n" + body], { type: "text/csv" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `traffic-${r.scope}-${rows[0].period}-${rows[rows.length - 1].period}.csv` });
    a.click(); URL.revokeObjectURL(url);
  };

  const covidPrev = prev.some((m) => ["2020", "2021", "2022"].includes(m.period.slice(0, 4)));
  const chg = prevSum ? fmt.pct((sum / prevSum - 1) * 100, lang, 1) : null;
  const lead0 = pick(lang,
    `За выбранный период — ${fmt.compact(sum, lang)} прибытий${chg ? `, ${chg} к предыдущему такому же периоду` : ""}.`,
    `${fmt.compact(sum, lang)} arrivals in the selected period${chg ? `, ${chg} vs the previous same-length period` : ""}.`,
    `Trong giai đoạn đã chọn — ${fmt.compact(sum, lang)} lượt khách${chg ? `, ${chg} so với giai đoạn liền trước cùng độ dài` : ""}.`);
  const lead = covidPrev && prevSum ? `${lead0} ${pick(lang, "Сравнение завышено: прошлый период захватывает ковидные 2020–2022.", "Inflated: the previous period includes COVID years 2020–2022.", "Mức so sánh bị phóng đại: giai đoạn trước bao gồm các năm COVID 2020–2022.")}` : lead0;

  return (
    <Block id="history" title={c.histTitle} lead={lead} explain="history" sources={r.sources}
      actions={<>
        <button onClick={() => setTable(!table)} aria-pressed={table} className="inline-flex h-8 items-center rounded-pill px-3 text-xs text-muted hover:bg-sunken hover:text-ink">{table ? t.chartView : t.tableView}</button>
        <button onClick={csv} className="inline-flex h-8 items-center gap-1.5 rounded-pill px-3 text-xs text-muted hover:bg-sunken hover:text-ink"><Download size={14} aria-hidden />{c.download}</button>
      </>}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <SegmentedControl size="sm" label={c.range} value={range} onChange={setRange}
          options={[{ value: "12", label: c.r1 }, { value: "36", label: c.r3 }, { value: "60", label: c.r5 }, { value: "all", label: c.rall }]} />
        {!intlOnly && <SegmentedControl size="sm" label={c.metricLbl} value={metric} onChange={setMetric}
          options={[{ value: "total", label: c.mTotal }, { value: "international", label: c.mIntl }, { value: "domestic", label: c.mDom }]} />}
        <SegmentedControl size="sm" label={c.viewLbl} value={view} onChange={setView}
          options={[{ value: "month", label: c.vMonth }, { value: "year", label: c.vYear }, { value: "overlay", label: c.vOverlay }]} />
      </div>

      <div className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 border-y border-line py-4 sm:grid-cols-4">
        <Stat label={c.statSum} value={fmt.compact(sum, lang)} hint={`${monthName(rows[0].period)} – ${monthName(rows[rows.length - 1].period)}`} />
        <Stat label={c.statAvg} value={fmt.compact(sum / rows.length, lang)} />
        <Stat label={c.statPeak} value={fmt.compact(val(peak), lang)} hint={monthName(peak.period)} />
        <Stat label={prevSum ? c.statPrev : c.stat2019}
          value={prevSum ? <Trend value={(sum / prevSum - 1) * 100}>{fmt.pct((sum / prevSum - 1) * 100, lang, 1)}</Trend> : <Trend value={v2019}>{fmt.pct(v2019, lang, 1)}</Trend>}
          hint={prevSum ? <>{c.stat2019}: <span className="num">{fmt.pct(v2019, lang, 1)}</span></> : pick(lang, "последние 12 мес.", "last 12 months", "12 tháng gần nhất")} />
      </div>

      {table ? (
        <div className="mt-4 max-h-[420px] overflow-auto">
          <DataTable head={[t.period, t.intl, t.dom, pick(lang, "Всего", "Total", "Tổng"), pick(lang, "Статус", "Status", "Trạng thái")]}
            rows={rows.map((m) => [m.period, fmt.int(m.international, lang), fmt.int(m.domestic, lang), fmt.int(m.total, lang),
              m.demo ? c.demoLegend : m.estimate ? c.estimateLegend : c.official])} />
        </div>
      ) : (
        <div className="mt-4 h-[320px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            {view === "overlay" ? (
              <LineChart data={overlay.data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="m" tickLine={false} axisLine={false} />
                <YAxis tickFormatter={(v) => fmt.compact(v, lang)} tickLine={false} axisLine={false} width={68} />
                {overlay.ys.map((y) => { const s = yearStyle(y); return (
                  <Line key={y} dataKey={String(y)} stroke={s.stroke} strokeWidth={s.w} strokeDasharray={s.dash} strokeOpacity={s.o}
                    dot={false} activeDot={{ r: 4, stroke: "rgb(var(--surface))", strokeWidth: 2 }} connectNulls isAnimationActive={!reduced} />); })}
                <Tooltip content={({ active, payload, label }) => !active || !payload?.length ? null : (
                  <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
                    <div className="mb-1 font-medium">{label}</div>
                    {[...payload].sort((a, b) => Number(b.dataKey) - Number(a.dataKey)).map((p) => (
                      <div key={String(p.dataKey)} className="flex justify-between gap-4"><span>{p.dataKey}</span><span>{fmt.int(p.value as number, lang)}</span></div>))}
                  </div>)} />
              </LineChart>
            ) : view === "year" ? (
              <ComposedChart data={years} margin={{ top: 28, right: 0, bottom: 0, left: 0 }} barCategoryGap="22%">
                {HATCH}
                <CartesianGrid vertical={false} />
                <XAxis dataKey="year" tickLine={false} axisLine={false} />
                <YAxis tickFormatter={(v) => fmt.compact(v, lang)} tickLine={false} axisLine={false} width={68} />
                <Bar dataKey="total" radius={[4, 4, 0, 0]} isAnimationActive={!reduced}
                  label={({ x, y, width, index }: { x: number; y: number; width: number; index: number }) => {
                    const d = years[index];
                    return <text x={x + width / 2} y={y - 8} textAnchor="middle" className="num" style={{ fontSize: 11, fill: "rgb(var(--ink))" }}>
                      {d.months < 12 ? c.monthsShort(d.months) : d.yoy != null ? fmt.pct(d.yoy, lang, 0) : ""}</text>;
                  }}>
                  {years.map((y) => <Cell key={y.year} fill={y.demo === y.months ? "url(#hatch-s1)" : y.months < 12 ? "rgb(var(--s1) / .55)" : "rgb(var(--s1))"} />)}
                </Bar>
                <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const d = payload[0].payload as (typeof years)[number];
                  return <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
                    <div className="mb-1 font-medium">{d.year}{d.months < 12 && ` · ${c.monthsShort(d.months)}`}</div>
                    <div>{fmt.int(d.total, lang)}</div>
                    {d.yoy != null && <div><Trend value={d.yoy} size={12}>{fmt.pct(d.yoy, lang, 1)}</Trend></div>}
                    {d.demo > 0 && <div className="text-warning">{c.demoMonths(d.demo)}</div>}
                  </div>;
                }} />
              </ComposedChart>
            ) : (
              <ComposedChart data={rows.map((m, i) => ({ ...m, v: val(m), avg: avg12[i] }))} margin={{ top: 8, right: 0, bottom: 0, left: 0 }} barCategoryGap={rows.length > 40 ? 1 : 3}>
                {HATCH}
                <CartesianGrid vertical={false} />
                <XAxis dataKey="period" tickLine={false} axisLine={false}
                  ticks={rows.length > 24 ? rows.filter((m) => m.period.endsWith("-01")).map((m) => m.period) : rows.filter((_, i) => i % 3 === 0).map((m) => m.period)}
                  tickFormatter={(p: string) => rows.length > 24 ? p.slice(0, 4) : `${t.months[Number(p.slice(5)) - 1]} ${p.slice(2, 4)}`} />
                <YAxis tickFormatter={(v) => fmt.compact(v, lang)} tickLine={false} axisLine={false} width={68} />
                <Bar dataKey="v" radius={[2, 2, 0, 0]} isAnimationActive={!reduced}>
                  {rows.map((m) => <Cell key={m.period} fill={m.demo ? "url(#hatch-s1)" : m.estimate ? "rgb(var(--s1) / .5)" : "rgb(var(--s1))"} />)}
                </Bar>
                <Line dataKey="avg" stroke="rgb(var(--ink))" strokeWidth={2} dot={false} isAnimationActive={!reduced} connectNulls />
                <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const d = payload[0].payload as MonthRow & { v: number; avg: number | null };
                  const ly = all.find((x) => x.period === `${Number(d.period.slice(0, 4)) - 1}${d.period.slice(4)}`);
                  return <div className="rounded border border-line bg-surface px-3 py-2 text-xs shadow-lift num">
                    <div className="mb-1 font-medium">{monthName(d.period)}</div>
                    <div className="flex justify-between gap-4"><span>{pick(lang, "Прибытий", "Arrivals", "Lượt khách")}</span><b>{fmt.int(d.v, lang)}</b></div>
                    {ly && <div className="flex justify-between gap-4"><span>{pick(lang, "К году назад", "vs last year", "so với năm trước")}</span><Trend value={(d.v / val(ly) - 1) * 100} size={12}>{fmt.pct((d.v / val(ly) - 1) * 100, lang, 1)}</Trend></div>}
                    {d.avg != null && <div className="flex justify-between gap-4 text-muted"><span>{pick(lang, "Среднее за 12 мес.", "12-mo average", "Trung bình 12 tháng")}</span><span>{fmt.int(d.avg, lang)}</span></div>}
                    {(d.demo || d.estimate) && <div className="mt-1 text-warning">{d.demo ? c.demoLegend : c.estimateLegend}</div>}
                  </div>;
                }} />
              </ComposedChart>
            )}
          </ResponsiveContainer>
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted">
        {view === "overlay" ? <>
          <LegendLine color="rgb(var(--s1))" w={3} label={String(lastY)} />
          {overlay.ys.includes(lastY - 1) && <LegendLine color="rgb(var(--s2))" w={2} label={String(lastY - 1)} />}
          {overlay.ys.includes(2019) && lastY - 1 !== 2019 && <LegendLine color="rgb(var(--ink))" w={1.5} dash label="2019" />}
          {overlay.ys.length > 3 && <LegendLine color="rgb(var(--muted) / .4)" w={1} label={pick(lang, "другие годы", "other years", "các năm khác")} />}
        </> : <>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-s1" aria-hidden />{c.official}</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-sm bg-s1/50" aria-hidden />{c.estimateLegend}</span>
          <span className="inline-flex items-center gap-1.5"><span className="hatch h-3 w-3 rounded-sm bg-s1/55" aria-hidden />{c.demoLegend}</span>
          {view === "month" && <LegendLine color="rgb(var(--ink))" w={2} label={pick(lang, "среднее за 12 мес.", "12-month average", "trung bình 12 tháng")} />}
        </>}
        <span className="ml-auto flex gap-2">
          {demoN > 0 && <Badge tone="demo">{c.demoMonths(demoN)}</Badge>}
          {estN > 0 && <Badge tone="estimate">{c.estimateLegend}: {estN}</Badge>}
        </span>
      </div>
    </Block>
  );
}

function LegendLine({ color, w, label, dash }: { color: string; w: number; label: string; dash?: boolean }) {
  return <span className="inline-flex items-center gap-1.5">
    <svg width="18" height="8" aria-hidden><line x1="0" y1="4" x2="18" y2="4" stroke={color} strokeWidth={w} strokeDasharray={dash ? "4 3" : undefined} /></svg>{label}</span>;
}

/** Country: arrivals by source market per year — small multiples, one hue, demo years hatched. */
export function MarketYears({ r }: { r: Report }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const list = (r.history?.by_market ?? []).filter((m) => m.years.length);
  if (!list.length) return null;
  const years = [...new Set(list.flatMap((m) => m.years.map((y) => y.year)))].sort();
  return (
    <Block id="by-market" title={c.byMarketTitle} explain="byMarket" sources={r.sources} className="mt-6"
      lead={pick(lang, "Каждая страна в своём масштабе: видно форму роста, а не только размер.", "Each country on its own scale: shows the shape of growth, not only size.", "Mỗi nước một thang đo riêng: thấy được hình dạng tăng trưởng, không chỉ quy mô.")}>
      <ul className="grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        {list.map((m) => {
          const max = Math.max(...m.years.map((y) => y.total), 1);
          const full = m.years.filter((y) => y.months === 12);
          const last = full[full.length - 1], prev = full[full.length - 2];
          const yoy = last && prev ? (last.total / prev.total - 1) * 100 : null;
          return (
            <li key={m.code}>
              <div className="flex items-baseline justify-between gap-2">
                <span className="font-medium">{tr(m.name, lang)}</span>
                <span className="text-sm num">{last ? `${fmt.compact(last.total, lang)} · ${last.year}` : ""} {yoy != null && <Trend value={yoy} size={12}>{fmt.pct(yoy, lang, 0)}</Trend>}</span>
              </div>
              <div className="mt-2 flex h-16 items-end gap-1" role="img"
                aria-label={m.years.map((y) => `${y.year}: ${fmt.compact(y.total, lang)}`).join(", ")}>
                {years.map((yr) => {
                  const y = m.years.find((x) => x.year === yr);
                  return <span key={yr} className="flex h-full flex-1 flex-col justify-end" title={y ? `${yr}: ${fmt.int(y.total, lang)}${y.months < 12 ? ` (${c.monthsShort(y.months)})` : ""}` : String(yr)}>
                    {y && <span className={cx("block rounded-t-sm", y.demo ? "hatch bg-s1/55" : y.months < 12 ? "bg-s1/50" : "bg-s1")} style={{ height: `${Math.max(2, (y.total / max) * 100)}%` }} />}
                  </span>;
                })}
              </div>
              <div className="mt-1 flex justify-between text-[11px] text-muted num"><span>{years[0]}</span><span>{years[years.length - 1]}</span></div>
            </li>
          );
        })}
      </ul>
    </Block>
  );
}
