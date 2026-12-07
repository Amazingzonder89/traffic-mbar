"use client";
import { CalendarHeart, CheckCircle2, CloudRain, ExternalLink, Landmark, Plane, Sparkles, Stamp, TrendingUp, Waves } from "lucide-react";
import { fmt } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { Driver, Horizon, NewsItem } from "@/lib/types";
import { Badge, Card, Trend, cx } from "../ui/primitives";

const DRIVER_ICON = { holiday: CalendarHeart, season: Waves, trend: TrendingUp };

export function Drivers({ drivers, children }: { drivers: Driver[]; children?: React.ReactNode }) {
  const { t, lang } = usePrefs();
  const max = Math.max(...drivers.map((d) => Math.abs(d.pct)), 1);
  return (
    <Card className="p-4 sm:p-6">
      <h3 className="text-lg font-semibold">{t.drivers}</h3>
      <p className="mb-4 text-sm text-muted"><span className="font-medium text-ink">{t.driversBase}.</span> {t.driversNote}</p>
      <ul className="flex flex-col gap-4">
        {drivers.map((d) => {
          const Icon = DRIVER_ICON[d.kind];
          const pos = d.pct >= 0;
          return (
            <li key={d.key} className="grid grid-cols-[2rem_1fr_auto] items-center gap-3">
              <span className="flex h-8 w-8 items-center justify-center rounded-pill bg-sunken text-accent-ink"><Icon size={16} aria-hidden /></span>
              <div className="min-w-0">
                <div className="text-sm">{lang === "ru" ? d.label_ru : d.label_en}</div>
                {/* diverging mini-bar: from the centre line, right = adds guests, left = takes away */}
                <div className="relative mt-1.5 h-1.5 rounded-pill bg-sunken" aria-hidden>
                  <span className="absolute top-0 h-1.5 w-px bg-muted" style={{ left: "50%" }} />
                  <span className={cx("absolute top-0 h-1.5 rounded-pill", pos ? "bg-positive" : "bg-negative")}
                    style={{ left: pos ? "50%" : `${50 - (Math.abs(d.pct) / max) * 50}%`, width: `${(Math.abs(d.pct) / max) * 50}%` }} />
                </div>
              </div>
              <Trend value={d.pct}><span className="text-sm font-medium">{fmt.pct(d.pct, lang, 1)}</span></Trend>
            </li>
          );
        })}
      </ul>
      {children}
    </Card>
  );
}

export function Meaning({ h }: { h: Horizon }) {
  const { t, lang } = usePrefs();
  return (
    <Card className="p-4 sm:p-6">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h3 className="text-lg font-semibold">{t.meaning}</h3>
        <Badge tone="neutral" title={t.interpretationTip} icon={<Sparkles size={12} aria-hidden />}>{t.interpretation}</Badge>
      </div>
      <ul className="flex flex-col gap-3">
        {h.recommendations[lang].map((r, i) => (
          <li key={i} className="flex gap-3 text-sm leading-relaxed"><CheckCircle2 size={18} className="mt-0.5 shrink-0 text-accent-ink" aria-hidden /><span className="text-pretty">{r}</span></li>
        ))}
      </ul>
    </Card>
  );
}

const TYPE_ICON: Record<string, typeof Stamp> = { visa: Stamp, flights: Plane, festival: CalendarHeart, weather: CloudRain, macro: Landmark, politics: Landmark };

export function EventsFeed({ news, onHover }: { news: NewsItem[]; onHover?: (date: string | null) => void }) {
  const { t, lang } = usePrefs();
  if (!news.length) return <p className="text-sm text-muted">{t.eventsEmpty}</p>;
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {news.map((n) => {
        const Icon = TYPE_ICON[n.type] ?? Landmark;
        return (
          <li key={n.id} onMouseEnter={() => onHover?.(n.date)} onMouseLeave={() => onHover?.(null)} onFocus={() => onHover?.(n.date)} onBlur={() => onHover?.(null)}>
            <Card as="article" className="flex h-full flex-col gap-2 p-4 transition-colors duration-fast hover:border-ink/30">
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                <span className="inline-flex items-center gap-1"><Icon size={13} aria-hidden />{t.eventType[n.type as keyof typeof t.eventType] ?? n.type}</span>
                <span aria-hidden>·</span>
                <time dateTime={n.date}>{fmt.date(n.date, lang)}</time>
                <span className="ml-auto"><Badge tone={n.impact > 0.15 ? "positive" : n.impact < -0.15 ? "negative" : "neutral"}
                  icon={<Trend value={n.impact * 100} size={12} />}>{t.impact} {fmt.dec(n.impact, lang, 1)}</Badge></span>
              </div>
              <h4 className="font-medium leading-snug">{n.title[lang]}</h4>
              <p className="text-sm text-muted text-pretty">{n.summary[lang]}</p>
              <div className="mt-auto flex items-center gap-2 pt-1 text-xs">
                {n.demo ? <Badge tone="demo">{t.demo}</Badge> :
                  <a href={n.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent-ink hover:underline">{n.source}<ExternalLink size={12} aria-hidden /></a>}
              </div>
            </Card>
          </li>
        );
      })}
    </ul>
  );
}
