"use client";
import { AlertTriangle, Banknote, CalendarDays, CloudRain, Newspaper, Search, ShieldCheck, Thermometer } from "lucide-react";
import Link from "next/link";
import { dlabel, fmt, pick, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Horizon, Markets as M, Risk, SignalDriver } from "@/lib/types";
import { Badge, Card, Sparkline, Trend, cx } from "../ui/primitives";
import { Block } from "../ui/Block";
import { Hint } from "../ui/Hint";

export const FLAG: Record<string, string> = { RU: "🇷🇺", KR: "🇰🇷", CN: "🇨🇳", KZ: "🇰🇿", JP: "🇯🇵", TW: "🇹🇼" };
import { ExternalLink } from "lucide-react";
import type { SourceInfo } from "@/lib/types";

export const FAMILY_ICON = { search: Search, temp: Thermometer, fx: Banknote, tone: Newspaper, holiday: CalendarDays, events: Newspaper, rain: CloudRain };

/** Signal drivers: a second group under «Что движет прогнозом». */
export function SignalDrivers({ items }: { items: SignalDriver[] }) {
  const { t, lang } = usePrefs();
  if (!items.length) return null;
  const max = Math.max(...items.map((d) => Math.abs(d.pct)), 1);
  return (
    <div className="mt-6 border-t border-line pt-5">
      <h4 className="font-medium">{t.driversSignals}</h4>
      <p className="mb-3 text-sm text-muted">{t.driversSignalsNote}</p>
      <ul className="flex flex-col gap-3">
        {items.map((d) => {
          const Icon = FAMILY_ICON[d.family] ?? Newspaper;
          const pos = d.pct >= 0;
          return (
            <li key={d.key} className="grid grid-cols-[2rem_1fr_auto] items-center gap-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-pill bg-lantern/15 text-warning"><Icon size={15} aria-hidden /></span>
              <div className="min-w-0">
                <div className="text-sm text-pretty">{dlabel(d, lang)}</div>
                <div className="relative mt-1.5 h-1.5 rounded-pill bg-sunken" aria-hidden>
                  <span className="absolute top-0 h-1.5 w-px bg-muted" style={{ left: "50%" }} />
                  <span className={cx("absolute top-0 h-1.5 rounded-pill", pos ? "bg-positive" : "bg-negative")}
                    style={{ left: pos ? "50%" : `${50 - (Math.abs(d.pct) / max) * 50}%`, width: `${(Math.abs(d.pct) / max) * 50}%` }} />
                </div>
              </div>
              <Trend value={d.pct * 3}><span className="text-sm font-medium">{fmt.pct(d.pct, lang, 1)}</span></Trend>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Value is shown neutrally (what happened); the small arrow is what it does to the forecast. */
function Chip({ icon: Icon, label, value, demo, tone }: { icon: typeof Search; label: string; value: string; demo?: boolean; tone?: "pos" | "neg" | null }) {
  const { t, lang } = usePrefs();
  const effect = tone === "pos" ? pick(lang, "повышает прогноз", "raises the forecast", "làm tăng dự báo")
    : tone === "neg" ? pick(lang, "снижает прогноз", "lowers the forecast", "làm giảm dự báo") : pick(lang, "почти не влияет", "little effect", "hầu như không ảnh hưởng");
  return (
    <span title={`${effect}${demo ? ` · ${t.demo}` : ""}`}
      className={cx("inline-flex items-center gap-1.5 rounded-pill border px-2.5 py-1 text-xs", demo ? "border-dashed border-line" : "border-line")}>
      <Icon size={12} aria-hidden className="text-muted" /><span className="text-muted">{label}</span> <span className="num font-medium text-ink">{value}</span>
      {tone && <Trend value={tone === "pos" ? 10 : -10} size={12} />}
      <span className="sr-only">{effect}</span>
    </span>
  );
}

export function MarketsPanel({ m, risk, hz, sources = [] }: { m: M; risk?: Risk; hz: "7" | "30" | "90"; sources?: SourceInfo[] }) {
  const { t, lang } = usePrefs();
  const maxMix = Math.max(...m.items.map((i) => i.mix_pct), 1);
  const anyDemo = m.items.some((i) => i.signals.search.demo || i.signals.temp.demo || i.signals.fx.demo);
  const src = { official: t.mixOfficial, flights: t.mixFlights, national: t.mixNational }[m.mix_source];
  const RiskIcon = risk?.level === "low" ? ShieldCheck : AlertTriangle;
  return (
    <Block id="markets" flat quietTitle title={t.marketsTitle} explain="markets" sources={sources}
      lead={<>{t.marketsLead(`${fmt.dec(m.intl_share, lang, 0)}%`)} {src.charAt(0).toUpperCase() + src.slice(1)}. {pick(lang, "Стрелка у сигнала — повышает он прогноз или снижает.", "The arrow on a signal shows whether it raises or lowers the forecast.", "Mũi tên cạnh tín hiệu cho biết tín hiệu đó làm tăng hay giảm dự báo.")}</>}
      actions={
        <div className="flex items-center gap-2">
          {risk && <Badge tone={risk.level === "high" ? "negative" : risk.level === "medium" ? "warning" : "positive"} title={t.riskTip}
            icon={<RiskIcon size={12} aria-hidden />}>{t.risk}: {t.riskLevel[risk.level]}</Badge>}
          {anyDemo && <Badge tone="demo" title={t.demoTip}>{t.demo}</Badge>}
        </div>}>
      <Card className="divide-y divide-line">
        {m.items.map((it) => {
          const o = it.outlook_pct[hz];
          const s = it.signals;
          return (
            <article key={it.code} className="grid gap-4 p-4 sm:p-5 lg:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_9rem]">
              <div>
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-lg font-semibold"><Link href={`/market/${it.code}/`} className="hover:text-accent-ink hover:underline">
                    <span aria-hidden className="mr-1.5">{FLAG[it.code]}</span>{tr(it.name, lang)}</Link></h3>
                  <span className="num text-sm text-muted">{fmt.dec(it.mix_pct, lang, 0)}%</span>
                </div>
                <div className="mt-2 h-2 rounded-pill bg-sunken" aria-hidden><div className="h-2 rounded-pill bg-s1" style={{ width: `${(it.mix_pct / maxMix) * 100}%` }} /></div>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">{t.share}<Hint text={t.hint.mix} /></p>
                <Link href={`/market/${it.code}/`} className="mt-2 inline-block text-xs font-medium text-accent-ink hover:underline">{t.openCountry}</Link>
              </div>
              <div className="flex flex-col gap-3">
                <div className="flex flex-wrap gap-2">
                  {s.search.yoy_pct != null && <Chip icon={Search} label={`${t.sigSearch} «${s.search.term}»`} value={fmt.pct(s.search.yoy_pct, lang)} demo={s.search.demo}
                    tone={(it.parts_30.search ?? 0) > 0.5 ? "pos" : (it.parts_30.search ?? 0) < -0.5 ? "neg" : null} />}
                  {s.temp.anom_c != null && <Chip icon={Thermometer} label={s.temp.anom_c < 0 ? t.colder : t.warmer}
                    value={`${fmt.dec(Math.abs(s.temp.anom_c), lang, 1)} °C`} demo={s.temp.demo}
                    tone={(it.parts_30.temp ?? 0) > 0.3 ? "pos" : (it.parts_30.temp ?? 0) < -0.3 ? "neg" : null} />}
                  {s.fx.yoy_pct != null && <Chip icon={Banknote} label={`${s.fx.ccy} ${t.sigFx}`} value={fmt.pct(s.fx.yoy_pct, lang)} demo={s.fx.demo}
                    tone={(it.parts_30.fx ?? 0) > 0.3 ? "pos" : (it.parts_30.fx ?? 0) < -0.3 ? "neg" : null} />}
                  {s.tone.delta != null && Math.abs(s.tone.delta) >= 0.2 && <Chip icon={Newspaper} label={t.sigTone}
                    value={s.tone.delta > 0 ? t.toneBetter : t.toneWorse} demo={s.tone.demo} tone={s.tone.delta > 0 ? "pos" : "neg"} />}
                </div>
                {s.search.spark.length > 4 && (
                  <div className="flex items-center gap-2 text-xs text-muted"><Sparkline values={s.search.spark} width={140} height={24} estimate={s.search.demo} />
                    {pick(lang, "просмотры статьи в Википедии, 26 недель", "Wikipedia article views, 26 weeks", "lượt xem bài viết trên Wikipedia, 26 tuần")}</div>
                )}
                {it.events.slice(0, 2).map((e) => (
                  <p key={e.id} className="flex items-start gap-2 text-sm">
                    <Trend value={e.impact * 100} size={14} /><span className="text-pretty">
                      {e.url && !e.demo ? <a href={e.url} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:decoration-ink">{tr(e.title, lang)}<ExternalLink size={11} className="ml-1 inline" aria-hidden /></a> : tr(e.title, lang)}
                      {" "}<span className="text-xs text-muted">{fmt.date(e.date, lang)}{e.source && !e.demo ? ` · ${e.source}` : ""}</span></span>
                  </p>
                ))}
              </div>
              <div className="flex flex-row items-center justify-between gap-2 lg:flex-col lg:items-end lg:justify-start">
                <span className="flex items-center gap-1.5 text-xs text-muted">{t.outlook}, {t[`d${hz}` as "d7"]}<Hint text={t.hint.outlook} align="end" /></span>
                <Trend value={o}><span className="text-xl font-bold num">{fmt.pct(o, lang)}</span></Trend>
                <span className="text-xs text-muted">{t.vsUsual}</span>
              </div>
            </article>
          );
        })}
      </Card>
      {risk && risk.tone_drops.length > 0 && (
        <p className="mt-3 text-sm text-warning">{risk.tone_drops.map((d) => `${tr(d.name, lang)}: ${t.toneDrop}`).join("; ")}</p>
      )}
      <p className="mt-3 text-xs text-muted">{t.modelNote(m.fit.n, Math.round(m.fit.prior_weight * 100))}</p>
    </Block>
  );
}
