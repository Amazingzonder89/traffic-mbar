"use client";
import { ArrowRight, CalendarHeart, CloudRain, ExternalLink, Landmark, Plane, Scale, Stamp } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { COPY } from "@/lib/explain";
import { fmt } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { NewsItem, Report, SourceInfo } from "@/lib/types";
import { Block } from "../ui/Block";
import { Badge, Card, Trend, cx } from "../ui/primitives";

export const TYPE_ICON: Record<string, typeof Stamp> = { visa: Stamp, flights: Plane, festival: CalendarHeart, weather: CloudRain, macro: Landmark, politics: Scale };

/** Impact as a 5-step scale: readable without numbers, colour + arrow + count of filled ticks. */
export function ImpactScale({ v }: { v: number }) {
  const { lang } = usePrefs();
  const n = Math.min(5, Math.round(Math.abs(v) * 5));
  const pos = v > 0;
  return (
    <span className="inline-flex items-center gap-1.5" title={`${lang === "ru" ? "влияние" : "impact"} ${fmt.dec(v, lang, 1)}`}>
      <Trend value={v * 100} size={13} />
      <span className="inline-flex gap-0.5" aria-hidden>
        {Array.from({ length: 5 }, (_, i) => <span key={i} className={cx("h-2.5 w-1 rounded-pill", i < n ? (pos ? "bg-positive" : "bg-negative") : "bg-line")} />)}
      </span>
      <span className="sr-only">{fmt.dec(v, lang, 1)}</span>
    </span>
  );
}

export function NewsCard({ n, city, onHover }: { n: NewsItem; city?: string | null; onHover?: (d: string | null) => void }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  const Icon = TYPE_ICON[n.type] ?? Landmark;
  return (
    <Card as="article" className="group flex h-full flex-col gap-2 p-4 transition-colors duration-fast hover:border-ink/30"
      onMouseEnter={() => onHover?.(n.date)} onMouseLeave={() => onHover?.(null)}>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1 font-medium text-ink"><Icon size={13} aria-hidden />{t.eventType[n.type as keyof typeof t.eventType] ?? n.type}</span>
        <time dateTime={n.date}>{fmt.date(n.date, lang, { day: "numeric", month: "long" })}</time>
        {city && <span>· {city}</span>}
        <span className="ml-auto"><ImpactScale v={n.impact} /></span>
      </div>
      <h4 className="font-medium leading-snug text-pretty">{n.title[lang]}</h4>
      <p className="text-sm text-muted text-pretty">{n.summary[lang]}</p>
      <div className="mt-auto flex items-center gap-2 pt-1 text-xs">
        {n.demo ? <><Badge tone="demo">{t.demo}</Badge><span className="text-muted">{c.demoNoLink}</span></> :
          <a href={n.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-accent-ink underline decoration-accent/30 underline-offset-2 hover:decoration-accent">
            {n.source}<ExternalLink size={12} aria-hidden /></a>}
      </div>
    </Card>
  );
}

export function TypeFilter({ types, value, onChange }: { types: string[]; value: string; onChange: (v: string) => void }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  return (
    <div role="group" aria-label={lang === "ru" ? "Тип события" : "Event type"} className="flex flex-wrap gap-1.5">
      {["all", ...types].map((ty) => {
        const Icon = ty === "all" ? null : TYPE_ICON[ty] ?? Landmark;
        const on = value === ty;
        return <button key={ty} onClick={() => onChange(ty)} aria-pressed={on}
          className={cx("inline-flex h-8 items-center gap-1.5 rounded-pill border px-3 text-xs font-medium transition-colors duration-fast",
            on ? "border-ink bg-ink text-bg" : "border-line text-muted hover:border-ink/30 hover:text-ink")}>
          {Icon && <Icon size={13} aria-hidden />}{ty === "all" ? c.filterAll : t.eventType[ty as keyof typeof t.eventType] ?? ty}
        </button>;
      })}
    </div>
  );
}

export function EventsSection({ r, onHover }: { r: Report; onHover?: (d: string | null) => void }) {
  const { t, lang } = usePrefs();
  const c = COPY[lang];
  const [ty, setTy] = useState("all");
  const types = useMemo(() => [...new Set(r.news.map((n) => n.type))], [r.news]);
  const list = r.news.filter((n) => ty === "all" || n.type === ty);
  const pos = r.news.filter((n) => n.impact > 0.15).length, neg = r.news.filter((n) => n.impact < -0.15).length;
  const lead = r.news.length ? (lang === "ru" ? `${r.news.length} событий за последние недели: ${pos} в плюс, ${neg} в минус.` : `${r.news.length} recent events: ${pos} positive, ${neg} negative.`) : t.eventsEmpty;
  return (
    <Block id="events" flat quietTitle title={t.events} lead={lead} explain="events" sources={r.sources}
      actions={<Link href="/sources/#news" className="inline-flex h-8 items-center gap-1 rounded-pill px-3 text-xs font-medium text-accent-ink hover:bg-sunken">{c.eventsAll}<ArrowRight size={13} aria-hidden /></Link>}>
      {types.length > 1 && <div className="mb-4"><TypeFilter types={types} value={ty} onChange={setTy} /></div>}
      {list.length ? <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{list.map((n) => <li key={n.id}><NewsCard n={n} onHover={onHover} /></li>)}</ul>
        : <p className="text-sm text-muted">{c.noEventsType}</p>}
    </Block>
  );
}

export function ago(iso: string | null, lang: "ru" | "en") {
  if (!iso) return null;
  const h = (Date.now() - new Date(iso).getTime()) / 36e5;
  if (h < 1) return lang === "ru" ? "меньше часа назад" : "under an hour ago";
  if (h < 48) return lang === "ru" ? `${Math.round(h)} ч назад` : `${Math.round(h)} h ago`;
  return lang === "ru" ? `${Math.round(h / 24)} дн. назад` : `${Math.round(h / 24)} d ago`;
}

export function SourceRow({ s }: { s: SourceInfo }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const a = ago(s.updated_at, lang);
  return (
    <li className="grid gap-1 border-t border-line py-3 first:border-t-0 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_9rem] sm:gap-4">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          {s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-accent-ink underline decoration-accent/30 underline-offset-2 hover:decoration-accent">{s.name}<ExternalLink size={12} aria-hidden /></a>
            : <span className="font-medium">{s.name}</span>}
          {s.demo && <Badge tone="demo">{c.demoSrc}</Badge>}
        </div>
        {s.gives && <p className="mt-0.5 text-sm text-muted text-pretty">{s.gives[lang]}</p>}
      </div>
      <div className="text-xs text-muted">
        {s.freq && s.freq.ru !== "—" && <div><span className="text-ink">{c.srcFreq}:</span> {s.freq[lang]}</div>}
        {s.feeds && s.feeds.ru !== "—" && <div><span className="text-ink">{c.srcFeeds}:</span> {s.feeds[lang]}</div>}
        {s.license && <div><span className="text-ink">{c.srcLicense}:</span> {s.license[lang]}</div>}
      </div>
      <div className={cx("text-xs sm:text-right", s.error ? "text-warning" : "text-muted")}>
        {s.error ? c.failed : a ? c.updatedAgo(a) : c.notYet}
      </div>
    </li>
  );
}

export function ReportSources({ r }: { r: Report }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const sorted = [...r.sources].sort((a, b) => Number(a.demo) - Number(b.demo));
  return (
    <Block id="sources" quietTitle title={c.sourcesTitle} explain="sources" sources={r.sources}
      lead={lang === "ru" ? "Всё, из чего собран этот отчёт. Демо-источники помечены и заменяются реальными автоматически." : "Everything this report is built from. Demo sources are flagged and replaced by real ones automatically."}
      actions={<Link href="/sources/" className="inline-flex h-8 items-center gap-1 rounded-pill px-3 text-xs font-medium text-accent-ink hover:bg-sunken">{c.seeSources}<ArrowRight size={13} aria-hidden /></Link>}>
      <ul>{sorted.map((s) => <SourceRow key={s.id} s={s} />)}</ul>
    </Block>
  );
}
