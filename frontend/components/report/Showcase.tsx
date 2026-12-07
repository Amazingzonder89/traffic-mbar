"use client";
import { useState } from "react";
import { usePrefs } from "@/lib/prefs";
import type { Report } from "@/lib/types";
import { ChartFrame } from "../charts/ChartFrame";
import { ForecastChart } from "../charts/ForecastChart";
import { CityPicker, LangToggle, ThemeToggle } from "../ui/chrome";
import { Badge, Button, Card, EmptyState, KpiStat, SegmentedControl, Skeleton, Sparkline, Toast, Tooltip, Trend } from "../ui/primitives";
import { DataStatus } from "../ui/status";
import { TideGauge } from "./TideGauge";

/** Living component catalogue (Storybook-equivalent): every component in every state, both themes via the header toggle. */
export function Showcase({ sample }: { sample: Report | null }) {
  const { t } = usePrefs();
  const [seg, setSeg] = useState("30");
  const h = sample?.horizons?.["30"];
  const S = ({ title, children }: { title: string; children: React.ReactNode }) => (
    <section className="border-t border-line py-8"><h2 className="mb-4 text-xl font-semibold">{title}</h2><div className="flex flex-wrap items-start gap-4">{children}</div></section>
  );
  const swatches = ["bg", "surface", "sunken", "line", "ink", "muted", "accent", "lantern", "positive", "negative", "warning", "info", "s1", "s2", "s3"];
  return (
    <div className="mx-auto max-w-page px-4 py-8 sm:px-6">
      <h1 className="text-3xl font-semibold">{t.showcase}</h1>
      <p className="mt-2 text-muted">DESIGN.md → tokens, components, states. Switch the theme in the header.</p>
      <S title="Tokens: colour">
        {swatches.map((s) => <div key={s} className="flex w-24 flex-col gap-1 text-xs"><span className="h-12 rounded border border-line" style={{ background: `rgb(var(--${s}))` }} />{s}</div>)}
      </S>
      <S title="Tokens: type">
        <div className="flex flex-col gap-2">
          <span className="font-display text-5xl font-semibold">Прилив 5xl</span><span className="font-display text-4xl num">727 тыс. 4xl</span>
          <span className="font-display text-3xl">Display 3xl</span><span className="font-display text-xl">Display xl</span>
          <span className="text-lg">IBM Plex Sans lg — текст и интерфейс</span><span className="text-base">base — Đà Nẵng, Phú Quốc, Huế</span><span className="text-sm text-muted">sm muted</span>
        </div>
      </S>
      <S title="Button">
        <Button variant="primary">{t.retry}</Button><Button>{t.addCity}</Button><Button variant="ghost">Ghost</Button>
        <Button variant="primary" loading>Loading</Button><Button disabled>Disabled</Button>
      </S>
      <S title="SegmentedControl"><SegmentedControl label="h" value={seg} onChange={setSeg} options={[{ value: "7", label: t.d7 }, { value: "30", label: t.d30 }, { value: "90", label: t.d90, disabled: true, hint: "disabled" }]} /></S>
      <S title="Badge"><Badge tone="demo">{t.demo}</Badge><Badge tone="estimate">{t.estimate}</Badge><Badge tone="warning">{t.stale(31)}</Badge>
        <Badge tone="positive">+0,6</Badge><Badge tone="negative">−0,4</Badge><Badge tone="info">info</Badge><Badge>neutral</Badge></S>
      <S title="Trend + Tooltip"><Trend value={8.4}>+8,4%</Trend><Trend value={-6}>−6%</Trend><Trend value={1}>+1%</Trend><Tooltip content={t.disclaimer}><span className="underline decoration-dotted">hover / focus</span></Tooltip></S>
      <S title="KpiStat">
        <Card className="w-56 px-4"><KpiStat label={t.kpiYoy} value="+10,2%" trend={10.2} hint={t.kpiYoyHint} /></Card>
        <Card className="w-56 px-4"><KpiStat label={t.kpiYoy} value="" loading /></Card>
        <Card className="w-56 px-4"><KpiStat label={t.kpiAirport} value="" state="empty" hint="no data" /></Card>
      </S>
      <S title="Sparkline"><Sparkline values={[3, 4, 3.5, 5, 6, 5.5, 7, 6.8, 7.5, 7, 8, 8.4]} /><Sparkline estimate values={[5, 4, 4.5, 5, 6, 5, 5, 6, 6.5, 7, 6, 6]} /></S>
      <S title="Skeleton"><Skeleton className="h-6 w-40" /><Skeleton className="h-24 w-64" /></S>
      <S title="Toast"><div className="w-80"><Toast tone="warning" onClose={() => {}}>{t.staleTip}</Toast></div><div className="w-80"><Toast tone="error">{t.errorTitle}</Toast></div></S>
      <S title="EmptyState">
        <div className="w-80"><EmptyState title={t.emptyTitle} body={t.emptyBody} /></div>
        <div className="w-80"><EmptyState tone="error" title={t.errorTitle} body={t.errorBody} action={<Button variant="primary">{t.retry}</Button>} /></div>
      </S>
      <S title="CityPicker / ThemeToggle / LangToggle"><div className="w-72"><CityPicker cities={[]} compact /></div><ThemeToggle /><LangToggle /></S>
      {sample && h && <>
        <S title="DataStatus"><DataStatus generatedAt={sample.generated_at} staleAfterHours={sample.stale_after_hours} dataMode={sample.data_mode} sources={sample.sources} /></S>
        <S title="TideGauge"><TideGauge h={h} /></S>
        <S title="ChartFrame: loaded / loading / empty">
          <div className="w-full"><ChartFrame title={t.chartTitle} unit={t.chartPerDay} height={240}><ForecastChart h={h} horizon={30} showLastYear highlightDate={null} /></ChartFrame></div>
          <div className="w-full lg:w-[48%]"><ChartFrame title={t.chartTitle} loading height={160}><div /></ChartFrame></div>
          <div className="w-full lg:w-[48%]"><ChartFrame title={t.chartTitle} empty={{ title: t.emptyTitle }}><div /></ChartFrame></div>
        </S>
      </>}
    </div>
  );
}
