"use client";
import { Moon, Search, Sun } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { LANG_NAMES, tr } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { CityIndexRow, Lang } from "@/lib/types";
import { SegmentedControl, cx } from "./primitives";

export function Logo() {
  return (
    <Link href="/" className="group inline-flex items-center gap-2" aria-label="traffic.mbar.vn">
      {/* four bars of rising height = days filling up, the last one marigold = an event */}
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden>
        <rect x="1" y="1" width="24" height="24" rx="7" fill="rgb(var(--accent))" />
        <rect x="5.5" y="14" width="3" height="6" rx="1.5" fill="rgb(var(--on-accent))" opacity=".55" />
        <rect x="10" y="11" width="3" height="9" rx="1.5" fill="rgb(var(--on-accent))" opacity=".75" />
        <rect x="14.5" y="8" width="3" height="12" rx="1.5" fill="rgb(var(--on-accent))" />
        <circle cx="20.5" cy="7" r="2.2" fill="rgb(var(--lantern))" />
      </svg>
      <span className="text-lg font-bold tracking-tight">traffic<span className="font-medium text-muted">.mbar.vn</span></span>
    </Link>
  );
}

export function ThemeToggle() {
  const { theme, setTheme, t } = usePrefs();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button onClick={() => setTheme(next)} aria-label={`${t.theme}: ${next === "dark" ? t.themeDark : t.themeLight}`}
      className="inline-flex h-9 w-9 items-center justify-center rounded-pill text-muted hover:bg-sunken hover:text-ink">
      {theme === "dark" ? <Sun size={18} aria-hidden /> : <Moon size={18} aria-hidden />}
    </button>
  );
}

export function LangToggle() {
  const { lang, setLang, t } = usePrefs();
  return <SegmentedControl size="sm" label={t.lang} value={lang} onChange={(v) => setLang(v as Lang)}
    options={(["ru", "en", "vi"] as Lang[]).map((l) => ({ value: l, label: l.toUpperCase(), hint: LANG_NAMES[l] }))} />;
}

/** Combobox: type a name in any language or the IATA code; ↑↓ Enter; «/» focuses it from anywhere. */
export function CityPicker({ cities, compact }: { cities: CityIndexRow[]; compact?: boolean }) {
  const { t, lang } = usePrefs();
  const router = useRouter();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const norm = (s: string) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d");
  const list = useMemo(() => {
    const n = norm(q.trim());
    return cities.filter((c) => !n || [c.iata, c.name.ru, c.name.en, c.name.vi ?? "", c.province].some((s) => norm(s).includes(n))).slice(0, 8);
  }, [q, cities]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT") { e.preventDefault(); input.current?.focus(); }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);
  const go = (iata: string) => { setOpen(false); setQ(""); router.push(`/${iata}/`); };
  return (
    <div className={cx("relative", compact ? "w-full sm:w-64" : "w-full")}>
      <label className="sr-only" htmlFor="city-search">{t.search}</label>
      <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
      <input id="city-search" ref={input} role="combobox" aria-expanded={open} aria-controls="city-list" aria-autocomplete="list"
        aria-activedescendant={open && list[active] ? `opt-${list[active].iata}` : undefined}
        value={q} placeholder={t.search} autoComplete="off"
        onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(0); }}
        onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, list.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          if (e.key === "Enter" && list[active]) go(list[active].iata);
          if (e.key === "Escape") { setOpen(false); input.current?.blur(); }
        }}
        className={cx("w-full rounded-pill border border-line bg-surface pl-9 pr-10 text-sm placeholder:text-muted focus:border-accent focus:outline-none",
          compact ? "h-9" : "h-12 text-base")} />
      <kbd className="pointer-events-none absolute right-3 top-1/2 hidden -translate-y-1/2 rounded border border-line px-1.5 text-xs text-muted sm:block">/</kbd>
      {open && (
        <ul id="city-list" role="listbox" className="absolute left-0 right-0 top-full z-40 mt-2 overflow-hidden rounded border border-line bg-surface py-1 shadow-lift">
          {list.length === 0 && <li className="px-4 py-3 text-sm text-muted">{t.searchEmpty}</li>}
          {list.map((c, i) => (
            <li key={c.iata} id={`opt-${c.iata}`} role="option" aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); go(c.iata); }} onMouseEnter={() => setActive(i)}
              className={cx("flex cursor-pointer items-center justify-between gap-3 px-4 py-2 text-sm", i === active && "bg-sunken")}>
              <span><span className="font-medium">{tr(c.name, lang)}</span> {lang !== "vi" && <span className="text-muted">{c.name.vi}</span>}</span>
              <span className="num text-xs text-muted">{c.iata}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Header({ cities }: { cities: CityIndexRow[] }) {
  const { t } = usePrefs();
  const path = usePathname();
  const nav = [{ href: "/country/", label: t.navCountry }, { href: "/markets/", label: t.navMarkets }, { href: "/compare/", label: t.navCompare },
    { href: "/sources/", label: t.navSources }, { href: "/about/", label: t.navAbout }];
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur supports-[backdrop-filter]:bg-bg/75">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">{t.skip}</a>
      <div className="mx-auto flex h-14 max-w-page items-center gap-3 px-4 sm:gap-5 sm:px-6">
        <Logo />
        <nav aria-label={t.home} className="hidden items-center gap-1 xl:flex">
          {nav.map((n) => (
            <Link key={n.href} href={n.href} aria-current={path?.startsWith(n.href) ? "page" : undefined}
              className={cx("whitespace-nowrap rounded-pill px-3 py-1.5 text-sm font-medium", path?.startsWith(n.href) || (n.href === "/markets/" && path?.startsWith("/market/")) ? "bg-ink text-bg" : "text-muted hover:text-ink")}>{n.label}</Link>
          ))}
        </nav>
        <div className="ml-auto hidden sm:block"><CityPicker cities={cities} compact /></div>
        <div className="ml-auto flex items-center gap-1 sm:ml-0"><LangToggle /><ThemeToggle /></div>
      </div>
      <nav aria-label={t.home} className="no-scrollbar mx-auto flex max-w-page gap-1 overflow-x-auto px-4 pb-2 sm:px-6 xl:hidden">
        {nav.map((n) => (
          <Link key={n.href} href={n.href} className={cx("whitespace-nowrap rounded-pill px-3 py-1 text-sm font-medium", path?.startsWith(n.href) ? "bg-ink text-bg" : "text-muted")}>{n.label}</Link>
        ))}
      </nav>
    </header>
  );
}

export function Crumbs({ items }: { items: { href?: string; label: string }[] }) {
  const { t } = usePrefs();
  return (
    <nav aria-label={t.home} className="text-sm text-muted">
      <ol className="flex flex-wrap items-center gap-1.5">
        <li><Link href="/" className="hover:text-ink">{t.home}</Link></li>
        {items.map((it, i) => (
          <li key={i} className="flex items-center gap-1.5"><span aria-hidden className="text-faint">/</span>
            {it.href ? <Link href={it.href} className="hover:text-ink">{it.label}</Link> : <span aria-current="page" className="text-ink">{it.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function Footer() {
  const { t } = usePrefs();
  return (
    <footer className="mt-20 border-t border-line">
      <div className="mx-auto flex max-w-page flex-col gap-2 px-4 py-8 text-sm text-muted sm:flex-row sm:justify-between sm:px-6">
        <div className="flex flex-col gap-1"><p>{t.footer}</p><p className="text-xs">{t.attribution}</p></div>
        <p className="flex gap-4"><Link href="/sources/" className="hover:text-ink">{t.sources}</Link><Link href="/about/" className="hover:text-ink">{t.navAbout}</Link><Link href="/showcase/" className="hover:text-ink">{t.showcase}</Link></p>
      </div>
    </footer>
  );
}
