"use client";
import { Check, ExternalLink } from "lucide-react";
import Link from "next/link";
import { Area, AreaChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmt, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Lang, MarketIndexRow, MarketReport, SeriesPoint } from "@/lib/types";
import { ChartFrame, DataTable } from "../charts/ChartFrame";
import { Block } from "../ui/Block";
import { Crumbs } from "../ui/chrome";
import { Hint } from "../ui/Hint";
import { Badge, Trend, cx } from "../ui/primitives";
import { NewsCard } from "./Events";

const tick = (lang: Lang) => (v: string) => fmt.date(v, lang, { day: "numeric", month: "short" });

function Tip({ active, payload, label, lang, unit }: { active?: boolean; payload?: { name: string; value: number; color: string }[]; label?: string; lang: Lang; unit?: string }) {
  if (!active || !payload?.length || !label) return null;
  return (
    <div className="rounded-md border border-line bg-surface px-3 py-2 text-xs shadow-lift">
      <div className="mb-1 font-medium">{fmt.date(label, lang, { day: "numeric", month: "long", year: "numeric" })}</div>
      {payload.filter((p) => p.value != null).map((p) => (
        <div key={p.name} className="flex items-center justify-between gap-4"><span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-pill" style={{ background: p.color }} />{p.name}</span><b className="num">{fmt.dec(p.value, lang, unit === "°C" ? 1 : 0)}{unit ? ` ${unit}` : ""}</b></div>
      ))}
    </div>
  );
}

function Series({ points, lang, name, unit, ly, zero, auto, height = 220 }: { points: SeriesPoint[]; lang: Lang; name: string; unit?: string; ly?: string; zero?: boolean; auto?: boolean; height?: number }) {
  const data = points.map((p) => ({ t: p.t, v: p.fc ? null : p.v, f: p.fc ? p.v : null, ly: p.ly ?? null }));
  const lastObs = [...points].reverse().find((p) => !p.fc);
  if (lastObs) { const i = data.findIndex((d) => d.t === lastObs.t); if (i >= 0) data[i].f = data[i].v; }
  const hasFc = points.some((p) => p.fc);
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} strokeDasharray="0" />
          <XAxis dataKey="t" tickFormatter={tick(lang)} tickLine={false} axisLine={false} minTickGap={36} />
          <YAxis tickLine={false} axisLine={false} width={44} tickFormatter={(v) => fmt.compact(v, lang)} domain={auto ? ["auto", "auto"] : undefined} />
          {zero && <ReferenceLine y={0} stroke="rgb(var(--muted))" strokeDasharray="0" />}
          <Tooltip content={<Tip lang={lang} unit={unit} />} />
          {ly && <Line dataKey="ly" name={ly} stroke="rgb(var(--muted))" strokeWidth={1.5} strokeDasharray="4 4" dot={false} isAnimationActive={false} />}
          <Line dataKey="v" name={name} stroke="rgb(var(--s1))" strokeWidth={2} dot={false} isAnimationActive={false} />
          {hasFc && <Line dataKey="f" name={`${name}, ${lang === "ru" ? "прогноз" : lang === "vi" ? "dự báo" : "forecast"}`} stroke="rgb(var(--s1))" strokeWidth={2} strokeDasharray="2 4" dot={false} isAnimationActive={false} />}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function Stat({ label, value, trend, hint, sub }: { label: string; value: string; trend?: number | null; hint?: string; sub?: string }) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-1.5 text-sm text-muted">{label}{hint && <Hint text={hint} />}</div>
      <div className="mt-1 text-2xl font-bold num">{trend != null ? <Trend value={trend}>{value}</Trend> : value}</div>
      {sub && <div className="text-xs text-muted">{sub}</div>}
    </div>
  );
}

export function MarketPage({ m }: { m: MarketReport }) {
  const { t, lang } = usePrefs();
  const name = tr(m.name, lang);
  const o = m.outlook_pct?.["30"];
  const place = m.weather.places[0] ? tr(m.weather.places[0], lang) : "";
  const anyDemo = m.weather.demo || m.interest.demo || m.fx.demo || m.tone.demo;
  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={[{ href: "/markets/", label: t.navMarkets }, { label: name }]} /></div>
      <div className="flex flex-wrap items-end justify-between gap-4 pb-6 pt-6">
        <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight sm:text-4xl"><span aria-hidden>{m.flag}</span>{name}</h1>
        {anyDemo && <Badge tone="demo" title={t.demoTip}>{t.demo}</Badge>}
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <section className="rounded-xl border border-line bg-surface p-5 sm:p-7">
          <h2 className="flex items-center gap-2 text-lg font-semibold">{t.whatHappens}<Hint text={t.hint.outlook} /></h2>
          <div className="mt-4 grid grid-cols-2 gap-4 border-b border-line pb-5 sm:grid-cols-4">
            <Stat label={t.outlook30} value={fmt.pct(o, lang)} trend={o} />
            <Stat label={t.nationalShare} value={m.national_mix_pct != null ? `${fmt.dec(m.national_mix_pct, lang, 0)}%` : "—"} />
            <Stat label={t.weatherHome} value={m.weather.now_c != null ? `${m.weather.now_c > 0 ? "+" : m.weather.now_c < 0 ? "−" : ""}${fmt.dec(Math.abs(m.weather.now_c), lang, 1)} °C` : "—"} sub={t.vsNormal} />
            <Stat label={t.fxTitle} value={fmt.pct(m.fx.yoy_pct, lang)} trend={m.fx.yoy_pct} sub={t.yoy} />
          </div>
          <ul className="mt-5 flex flex-col gap-2.5">
            {(tr(m.summary, lang) || []).map((s, i) => <li key={i} className="flex gap-2.5 text-[15px] leading-relaxed"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-pill bg-accent" />{s}</li>)}
          </ul>
        </section>
        <section className="rounded-xl bg-ink p-5 text-bg sm:p-7 lg:self-start">
          <h2 className="text-lg font-semibold">{t.tipsTitle}</h2>
          <ul className="mt-4 flex flex-col gap-3">
            {(tr(m.tips, lang) || []).map((x, i) => (
              <li key={i} className="flex gap-3 text-[15px] leading-relaxed">
                <span className="mt-1 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-pill bg-bg/15"><Check size={13} aria-hidden /></span>{x}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {m.holidays.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl font-semibold">{t.holidaysTitle}</h2>
          <p className="mt-1 text-sm text-muted">{t.holidaysLead}</p>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {m.holidays.map((h) => (
              <li key={h.key + h.start} className="rounded-lg border border-line bg-surface p-4">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-lg font-bold num">{tr(h.when, lang)}</span>
                  <span className={cx("text-xs", h.in_days <= 30 ? "font-semibold text-warning" : "text-muted")}>{t.inDays(h.in_days)}</span>
                </div>
                <p className="mt-1 font-medium">{tr(h.name, lang)}</p>
                <p className="mt-1 text-sm text-muted">{tr(h.about, lang)}</p>
                <p className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  <span className={cx("rounded-pill border px-2 py-0.5", h.confidence === "confirmed" ? "border-positive/40 text-positive" : "border-dashed border-line text-muted")}>{t.conf[h.confidence]}</span>
                  {h.url && <a href={h.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent-ink hover:underline">{t.sourceLink}<ExternalLink size={11} aria-hidden /></a>}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-10">
        <h2 className="text-xl font-semibold">{t.whereTheyGo}</h2>
        <p className="mt-1 text-sm text-muted">{t.whereLead}</p>
        <ul className="mt-4 divide-y divide-line rounded-lg border border-line bg-surface">
          {m.cities.map((c) => (
            <li key={c.iata}>
              <Link href={`/${c.iata}/`} className="grid grid-cols-[minmax(0,1fr)_5rem_5.5rem] items-center gap-3 p-4 hover:bg-sunken/60 sm:grid-cols-[12rem_minmax(0,1fr)_5rem_6rem]">
                <span className="font-medium">{tr(c.name, lang)}</span>
                <span className="hidden h-2 rounded-pill bg-sunken sm:block" aria-hidden><span className="block h-2 rounded-pill bg-s1" style={{ width: `${Math.min(100, c.mix_pct)}%` }} /></span>
                <span className="text-right num text-muted">{fmt.dec(c.mix_pct, lang, 0)}%</span>
                <span className="text-right"><Trend value={c.outlook_pct["30"]}><span className="font-semibold">{fmt.pct(c.outlook_pct["30"], lang)}</span></Trend></span>
              </Link>
            </li>
          ))}
          {m.cities.length === 0 && <li className="p-4 text-sm text-muted">{t.noData}</li>}
        </ul>
      </section>

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <ChartFrame title={t.weatherHome} unit={t.weatherLead(place)} height={220}
          table={<DataTable head={[t.period, "°C"]} rows={m.weather.points.map((p) => [fmt.date(p.t, lang), `${fmt.dec(p.v, lang, 1)}${p.fc ? " *" : ""}`])} />}
          empty={m.weather.points.length ? null : { title: t.noData }}>
          <Series points={m.weather.points} lang={lang} name="°C" unit="°C" zero />
        </ChartFrame>
        <ChartFrame title={t.interestTitle} unit={t.interestLead(m.interest.wiki ?? "—")} height={220}
          table={<DataTable head={[t.period, t.value, t.lastYear]} rows={m.interest.points.map((p) => [fmt.date(p.t, lang), fmt.int(p.v, lang), fmt.int(p.ly, lang)])} />}
          empty={m.interest.points.length ? null : { title: t.noData }}
          footnote={m.interest.yoy_pct != null ? <>{t.yoy}: <b className="num">{fmt.pct(m.interest.yoy_pct, lang)}</b></> : undefined}>
          <Series points={m.interest.points} lang={lang} name={m.interest.term ?? t.interestTitle} ly={t.lastYear} />
        </ChartFrame>
        <ChartFrame title={t.fxTitle} unit={t.fxLead(m.fx.ccy)} height={220}
          table={<DataTable head={[t.period, "VND"]} rows={m.fx.points.map((p) => [fmt.date(p.t, lang), fmt.dec(p.v, lang, 2)])} />}
          empty={m.fx.points.length ? null : { title: t.noData }}
          footnote={<>{t.yoy}: <b className="num">{fmt.pct(m.fx.yoy_pct, lang)}</b>; {t.m3}: <b className="num">{fmt.pct(m.fx.m3_pct, lang)}</b></>}>
          <Series points={m.fx.points} lang={lang} name={`VND / 1 ${m.fx.ccy}`} auto />
        </ChartFrame>
        <ChartFrame title={t.toneTitle} unit={t.toneLead} height={220}
          table={<DataTable head={[t.period, t.value]} rows={m.tone.points.map((p) => [fmt.date(p.t, lang), fmt.dec(p.v, lang, 2)])} />}
          empty={m.tone.points.length ? null : { title: t.noData }}>
          <div className="h-full w-full">
            <ResponsiveContainer>
              <AreaChart data={m.tone.points} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="t" tickFormatter={tick(lang)} tickLine={false} axisLine={false} minTickGap={36} />
                <YAxis tickLine={false} axisLine={false} width={44} tickFormatter={(v) => fmt.dec(v, lang, 1)} />
                <ReferenceLine y={0} stroke="rgb(var(--muted))" />
                <Tooltip content={<Tip lang={lang} />} />
                <Area dataKey="v" name={t.toneTitle} stroke="rgb(var(--s3))" strokeWidth={2} fill="rgb(var(--s3) / .15)" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </ChartFrame>
      </div>

      {m.news.length > 0 && (
        <section className="mt-10">
          <h2 className="text-xl font-semibold">{t.newsAbout}</h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{m.news.map((n) => <li key={n.id}><NewsCard n={n} /></li>)}</ul>
        </section>
      )}

      {m.years.length > 0 && (
        <Block title={t.yearsTitle} explain="byMarket" sources={m.sources} className="mt-10">
          <ul className="flex flex-col gap-2">
            {m.years.map((y) => {
              const max = Math.max(...m.years.map((x) => x.total));
              return (
                <li key={y.year} className="grid grid-cols-[3.5rem_minmax(0,1fr)_6rem] items-center gap-3 text-sm">
                  <span className="num text-muted">{y.year}</span>
                  <span className="h-3 rounded-sm bg-sunken"><span className={cx("block h-3 rounded-sm", y.demo ? "bg-s1/40 hatch" : "bg-s1")} style={{ width: `${(y.total / max) * 100}%` }} /></span>
                  <span className="text-right num">{fmt.compact(y.total, lang)}{y.months < 12 && <span className="text-xs text-muted"> ({y.months})</span>}</span>
                </li>
              );
            })}
          </ul>
        </Block>
      )}

      <Block title={t.sources} explain="marketPage" sources={m.sources} className="mt-10" flat>
        <p className="text-sm text-muted">{t.attribution}</p>
      </Block>
    </div>
  );
}

/** /markets/ — all guest countries at a glance. */
export function MarketsIndex({ rows }: { rows: MarketIndexRow[] }) {
  const { t, lang } = usePrefs();
  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={[{ label: t.navMarkets }]} /></div>
      <h1 className="mt-6 text-3xl font-bold tracking-tight sm:text-4xl">{t.marketsPageTitle}</h1>
      <p className="measure mt-2 text-muted">{t.marketsPageLead}</p>
      <MarketCards rows={rows} className="mt-8" />
    </div>
  );
}

export function MarketCards({ rows, className }: { rows: MarketIndexRow[]; className?: string }) {
  const { t, lang } = usePrefs();
  return (
    <ul className={cx("grid gap-3 sm:grid-cols-2 lg:grid-cols-3", className)}>
      {rows.map((r) => (
        <li key={r.code}>
          <Link href={`/market/${r.code}/`} className="flex h-full flex-col rounded-lg border border-line bg-surface p-5 transition-colors hover:border-accent">
            <div className="flex items-start justify-between gap-3">
              <span className="text-lg font-semibold"><span aria-hidden className="mr-2">{r.flag}</span>{tr(r.name, lang)}</span>
              <span className="text-right">
                <Trend value={r.outlook_30}><span className="text-xl font-bold">{fmt.pct(r.outlook_30, lang)}</span></Trend>
                <span className="block text-xs text-muted">{t.outlook30}</span>
              </span>
            </div>
            <dl className="mt-4 grid grid-cols-3 gap-2 text-sm">
              <div><dt className="text-xs text-muted">{t.share}</dt><dd className="font-semibold num">{r.mix_pct != null ? `${fmt.dec(r.mix_pct, lang, 0)}%` : "—"}</dd></div>
              <div><dt className="text-xs text-muted">{t.tempVsNormal}</dt><dd className="font-semibold num">{r.temp_c != null ? `${r.temp_c > 0 ? "+" : r.temp_c < 0 ? "−" : ""}${fmt.dec(Math.abs(r.temp_c), lang, 1)}°` : "—"}</dd></div>
              <div><dt className="text-xs text-muted">{t.sigFx}</dt><dd className="font-semibold num">{fmt.pct(r.fx_yoy, lang)}</dd></div>
            </dl>
            {r.next_holiday && (
              <p className="mt-4 border-t border-line pt-3 text-sm">
                <span className="text-muted">{t.nextHoliday}: </span>{tr(r.next_holiday.name, lang)}
                <span className="ml-1 font-semibold text-warning num">{tr(r.next_holiday.when, lang)}</span>
              </p>
            )}
          </Link>
        </li>
      ))}
    </ul>
  );
}
