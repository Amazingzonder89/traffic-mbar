"use client";
import { ExternalLink, Rss, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { COPY } from "@/lib/explain";
import { pick, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { SourcesPayload } from "@/lib/types";
import { Crumbs } from "../ui/chrome";
import { Card } from "../ui/primitives";
import { NewsCard, SourceRow, TypeFilter } from "./Events";

const ORDER = ["stats", "signals", "news", "flights", "holidays"];

export function SourcesPage({ p }: { p: SourcesPayload }) {
  const { lang } = usePrefs();
  const c = COPY[lang];
  const [ty, setTy] = useState("all");
  const [city, setCity] = useState("all");
  const [q, setQ] = useState("");
  const groups = ORDER.filter((g) => p.sources.some((s) => s.group === g));
  const real = p.sources.filter((s) => !s.demo);
  const okN = real.filter((s) => s.connected && !s.error).length;
  const types = useMemo(() => [...new Set(p.news.map((n) => n.type))], [p.news]);
  const cities = useMemo(() => {
    const m = new Map<string, string>();
    p.news.forEach((n) => n.city && m.set(n.city.iata, tr(n.city.name, lang)));
    return [...m.entries()];
  }, [p.news, lang]);
  const news = p.news.filter((n) => (ty === "all" || n.type === ty)
    && (city === "all" || (city === "VN" ? !n.city : n.city?.iata === city))
    && (!q || `${tr(n.title, lang)} ${tr(n.summary, lang)} ${n.source}`.toLowerCase().includes(q.toLowerCase())));

  return (
    <div className="mx-auto max-w-page px-4 sm:px-6">
      <div className="pt-5"><Crumbs items={[{ label: c.sourcesPage }]} /></div>
      <header className="grid gap-6 pb-8 pt-6 lg:grid-cols-[1.3fr_1fr] lg:items-end lg:pt-10">
        <div>
          <h1 className="text-3xl font-semibold sm:text-4xl">{c.sourcesPage}</h1>
          <p className="measure mt-4 text-lg leading-8 text-muted text-pretty">{c.sourcesLead}</p>
        </div>
        <dl className="grid grid-cols-3 gap-4 border-y border-line py-4 lg:border-y-0 lg:border-l lg:py-0 lg:pl-8">
          <div><dt className="text-xs text-muted">{pick(lang, "Источников", "Sources", "Nguồn")}</dt><dd className="font-display text-2xl font-semibold num">{real.length}</dd></div>
          <div><dt className="text-xs text-muted">{pick(lang, "Работают", "Working", "Đang hoạt động")}</dt><dd className="font-display text-2xl font-semibold num">{okN}</dd></div>
          <div><dt className="text-xs text-muted">{pick(lang, "Новостей, 120 дн.", "News, 120 d", "Tin tức, 120 ngày")}</dt><dd className="font-display text-2xl font-semibold num">{p.news.length}</dd></div>
        </dl>
      </header>

      <div className="grid gap-6">
        {groups.map((g) => (
          <Card key={g} className="p-4 sm:p-6">
            <h2 className="mb-2 text-xl font-semibold">{tr(p.groups[g], lang) || g}</h2>
            <ul>{p.sources.filter((s) => s.group === g).sort((a, b) => Number(a.demo) - Number(b.demo) || Number(b.connected) - Number(a.connected))
              .map((s) => <SourceRow key={s.id} s={s} />)}</ul>
          </Card>
        ))}
      </div>

      <section className="mt-10" aria-labelledby="feeds-title">
        <h2 id="feeds-title" className="mb-4 text-xl font-semibold">{c.feedsTitle}</h2>
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {p.feeds.map((f) => (
            <li key={f.url}><a href={f.url} target="_blank" rel="noopener noreferrer"
              className="flex h-full items-start gap-2 rounded border border-line bg-surface px-3 py-2.5 text-sm hover:border-ink/30">
              <Rss size={14} className="mt-0.5 shrink-0 text-warning" aria-hidden />
              <span className="min-w-0"><span className="block font-medium">{f.name}</span>
                <span className="block truncate text-xs text-muted">{f.url.replace(/^https?:\/\//, "")}</span>
                <span className="text-xs text-muted">{f.kind === "stats" ? pick(lang, "цифры провинций", "provincial figures", "số liệu các tỉnh") : pick(lang, "события", "events", "sự kiện")}</span></span>
              <ExternalLink size={12} className="ml-auto mt-1 shrink-0 text-muted" aria-hidden />
            </a></li>
          ))}
        </ul>
      </section>

      <section id="news" className="mt-12 scroll-mt-24" aria-labelledby="news-title">
        <h2 id="news-title" className="mb-4 text-xl font-semibold">{c.newsArchive}</h2>
        <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center">
          <TypeFilter types={types} value={ty} onChange={setTy} />
          <div className="flex gap-2 lg:ml-auto">
            <label className="sr-only" htmlFor="news-city">{c.allCities}</label>
            <select id="news-city" value={city} onChange={(e) => setCity(e.target.value)}
              className="h-9 rounded-pill border border-line bg-surface px-3 text-sm">
              <option value="all">{c.allCities}</option>
              <option value="VN">{c.countryWide}</option>
              {cities.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <div className="relative">
              <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={c.searchNews} aria-label={c.searchNews}
                className="h-9 w-48 rounded-pill border border-line bg-surface pl-8 pr-3 text-sm placeholder:text-muted focus:border-accent focus:outline-none" />
            </div>
          </div>
        </div>
        {news.length ? (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {news.map((n) => <li key={n.id}><NewsCard n={n} city={n.city ? tr(n.city.name, lang) : c.countryWide} /></li>)}
          </ul>
        ) : <p className="text-sm text-muted">{c.noEventsType}</p>}
      </section>
    </div>
  );
}
