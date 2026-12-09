"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { dict, type Dict } from "./i18n";
import type { Lang } from "./types";

type Theme = "light" | "dark";
interface Prefs { lang: Lang; setLang: (l: Lang) => void; theme: Theme; setTheme: (t: Theme) => void; t: Dict }
const Ctx = createContext<Prefs | null>(null);

function read<T extends string>(k: string, fallback: T): T {
  try { return (localStorage.getItem(k) as T) || fallback; } catch { return fallback; }
}
function write(k: string, v: string) { try { localStorage.setItem(k, v); } catch { /* private mode */ } }

export function PrefsProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangS] = useState<Lang>("ru");
  const [theme, setThemeS] = useState<Theme>("light");
  useEffect(() => {
    const l = read<string>("lang", "");
    setLangS(l === "ru" || l === "en" || l === "vi" ? l : navigator.language?.startsWith("vi") ? "vi" : navigator.language?.startsWith("en") ? "en" : "ru");
    setThemeS((document.documentElement.dataset.theme as Theme) || "light");
  }, []);
  const setLang = useCallback((l: Lang) => { setLangS(l); write("lang", l); document.documentElement.lang = l; }, []);
  const setTheme = useCallback((t: Theme) => { setThemeS(t); write("theme", t); document.documentElement.dataset.theme = t; }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  return <Ctx.Provider value={{ lang, setLang, theme, setTheme, t: dict[lang] as Dict }}>{children}</Ctx.Provider>;
}

export function usePrefs() {
  const c = useContext(Ctx);
  if (!c) throw new Error("PrefsProvider missing");
  return c;
}

/** Runs before paint: no theme flash. */
export const themeScript = `(function(){try{var t=localStorage.getItem('theme');if(!t){t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}document.documentElement.dataset.theme=t;var l=localStorage.getItem('lang');if(l)document.documentElement.lang=l}catch(e){document.documentElement.dataset.theme='light'}})()`;
