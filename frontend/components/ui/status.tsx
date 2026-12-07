"use client";
import { AlertTriangle, Clock, Database, FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { fmt } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { SourceInfo } from "@/lib/types";
import { Badge, cx } from "./primitives";

/** Data-honesty strip: demo / stale / partial + source list with update times. */
export function DataStatus({ generatedAt, staleAfterHours, dataMode, sources, className }:
  { generatedAt: string; staleAfterHours: number; dataMode: "demo" | "mixed" | "live"; sources: SourceInfo[]; className?: string }) {
  const { t, lang } = usePrefs();
  const [ageH, setAgeH] = useState<number | null>(null);
  useEffect(() => { setAgeH(Math.floor((Date.now() - new Date(generatedAt).getTime()) / 36e5)); }, [generatedAt]);
  const stale = ageH != null && ageH > staleAfterHours;
  const broken = sources.filter((s) => s.error);
  return (
    <div className={cx("flex flex-wrap items-center gap-2 text-xs text-muted", className)}>
      <span className="inline-flex items-center gap-1"><Clock size={13} aria-hidden />{t.updated} {fmt.date(generatedAt, lang, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span>
      {dataMode === "demo" && <Badge tone="demo" title={t.demoTip} icon={<FlaskConical size={12} aria-hidden />}>{t.demo}</Badge>}
      {dataMode === "mixed" && <Badge tone="estimate" title={t.mixedTip} icon={<FlaskConical size={12} aria-hidden />}>{t.mixed}</Badge>}
      {stale && <Badge tone="warning" title={t.staleTip} icon={<Clock size={12} aria-hidden />}>{t.stale(ageH!)}</Badge>}
      {broken.length > 0 && <Badge tone="warning" title={broken.map((b) => b.name).join(", ")} icon={<AlertTriangle size={12} aria-hidden />}>{t.partialBadge}</Badge>}
      <details className="group relative">
        <summary className="inline-flex cursor-pointer list-none items-center gap-1 rounded-pill px-2 py-0.5 hover:bg-sunken hover:text-ink">
          <Database size={13} aria-hidden />{t.sources} <span className="num">{sources.length}</span>
        </summary>
        <ul className="absolute left-0 z-30 mt-2 w-80 rounded border border-line bg-surface p-3 text-xs shadow-lift">
          {sources.length === 0 && <li>{t.sourcesNone}</li>}
          {sources.map((s) => (
            <li key={s.id} className="flex justify-between gap-3 py-1">
              <span className={cx(s.error && "text-negative")}>{s.name}{s.demo && <span className="text-warning"> · {t.demo.toLowerCase()}</span>}</span>
              <span className="num shrink-0 text-muted">{s.updated_at ? fmt.date(s.updated_at, lang, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—"}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}
